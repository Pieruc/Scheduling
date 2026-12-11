package it.unicam.flowsync.planning;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import it.unicam.flowsync.AbstractApiTest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.TemporalAdjusters;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.hasItem;
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * Interpretazione (A.4) con l'LLM locale acceso, contro un server finto compatibile OpenAI. L'LLM legge solo
 * l'intenzione; ogni campo si ricontrolla e, se non va o l'LLM non risponde, valgono le regole.
 */
class LlmInterpretApiTest extends AbstractApiTest {

    private static final String AUTH = org.springframework.http.HttpHeaders.AUTHORIZATION;
    private static final ObjectMapper JSON = new ObjectMapper();
    private static HttpServer llm;
    private static volatile String answer;               // content che il finto LLM restituisce
    private static volatile long delayMs;
    private static volatile String lastBody;

    @BeforeAll
    static void startFakeLlm() throws IOException {
        llm = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        llm.createContext("/v1/chat/completions", exchange -> {
            lastBody = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            byte[] body = JSON.writeValueAsBytes(Map.of("choices",
                    List.of(Map.of("message", Map.of("role", "assistant", "content", answer)))));
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        llm.setExecutor(java.util.concurrent.Executors.newCachedThreadPool());   // una risposta lenta non blocca le altre
        llm.start();
    }

    @AfterAll
    static void stopFakeLlm() {
        llm.stop(0);
    }

    @DynamicPropertySource
    static void llmUrl(DynamicPropertyRegistry registry) {
        registry.add("flowsync.llm.enabled", () -> true);
        registry.add("flowsync.llm.base-url", () -> "http://127.0.0.1:" + llm.getAddress().getPort() + "/v1");
        registry.add("flowsync.llm.model", () -> "gemma-finto");
        registry.add("flowsync.llm.timeout", () -> "PT1S");
    }

    private static LocalDate nextMonday() {
        return LocalDate.now(ZoneId.of("Europe/Rome")).with(TemporalAdjusters.next(DayOfWeek.MONDAY));
    }

    private org.springframework.test.web.servlet.ResultActions interpret(String text) throws Exception {
        return mvc.perform(post("/api/v1/plan-requests/interpret").header(AUTH, bearer("pianificatore"))
                .contentType(MediaType.APPLICATION_JSON).content(JSON.writeValueAsString(Map.of("text", text))));
    }

    @Test
    void theLlmReadingIsUsedAndInventedCodesAreDropped() throws Exception {
        LocalDate monday = nextMonday();
        delayMs = 0;
        answer = JSON.writeValueAsString(Map.of("orderIds", List.of("C-101", "C-999"), "from", monday.toString(),
                "to", monday.plusDays(2).toString(), "avoidOvertime", true, "onTime", false, "fewSetups", false));
        // il testo non nomina commesse né straordinari: se escono, li ha letti l'LLM
        interpret("Metti in calendario la staffa del cliente Rossi a inizio settimana prossima, senza fare ore extra")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderIds", contains("C-101")))
                .andExpect(jsonPath("$.horizonStart").value(startsWith(monday + "T08:00:00")))
                .andExpect(jsonPath("$.horizonEnd").value(startsWith(monday.plusDays(2) + "T17:00:00")))
                .andExpect(jsonPath("$.weights.overtime").value(8))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem(startsWith("Commessa C-999 indicata dall'LLM"))))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem(startsWith("Periodo letto dalla richiesta (LLM)"))))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem(startsWith("Richiesta letta dall'LLM locale (gemma-finto)"))));
        // il prompt porta il calendario, le commesse e lo schema della risposta
        assertThat(lastBody).contains("\"model\":\"gemma-finto\"", "json_schema", "C-101", monday.toString(),
                "prossima settimana");
    }

    @Test
    void aPeriodInThePastFallsBackToTheRules() throws Exception {
        LocalDate past = LocalDate.now(ZoneId.of("Europe/Rome")).minusDays(10);
        delayMs = 0;
        answer = JSON.writeValueAsString(Map.of("orderIds", List.of("C-102"), "from", past.toString(),
                "to", past.plusDays(4).toString(), "avoidOvertime", false, "onTime", false, "fewSetups", false));
        interpret("Pianifica C-102 la prossima settimana")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderIds", contains("C-102")))
                .andExpect(jsonPath("$.horizonStart").value(startsWith(nextMonday() + "T08:00:00")))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem(org.hamcrest.Matchers.containsString("non è valido"))));
    }

    @Test
    void anUnreadableAnswerFallsBackToTheRules() throws Exception {
        delayMs = 0;
        answer = "Certo! Ecco la pianificazione che mi hai chiesto.";
        interpret("Pianifica C-102 la prossima settimana, evita gli straordinari")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderIds", contains("C-102")))
                .andExpect(jsonPath("$.weights.overtime").value(8))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem("LLM locale non disponibile: richiesta letta con le regole.")));
    }

    @Test
    void onlyTheEndMeansFromToday() throws Exception {
        LocalDate today = LocalDate.now(ZoneId.of("Europe/Rome"));
        delayMs = 0;
        java.util.Map<String, Object> m = new java.util.HashMap<>(Map.of("orderIds", List.of("C-101"), "to",
                today.plusDays(8).toString(), "avoidOvertime", false, "onTime", true, "fewSetups", false));
        m.put("from", null);
        answer = JSON.writeValueAsString(m);
        interpret("Mi serve la 101 entro la settimana prossima, è urgente")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.horizonEnd").value(startsWith(today.plusDays(8) + "T17:00:00")))
                .andExpect(jsonPath("$.weights.punctuality").value(9))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem(startsWith("Periodo letto dalla richiesta (LLM)"))));
    }

    @Test
    void aSlowLlmFallsBackToTheRules() throws Exception {
        delayMs = 2500;                                  // oltre il timeout di 1 s
        answer = "{}";
        interpret("Pianifica C-103 la prossima settimana")
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderIds", contains("C-103")))
                .andExpect(jsonPath("$.preferences[*]").value(hasItem("LLM locale non disponibile: richiesta letta con le regole.")));
        delayMs = 0;
    }
}
