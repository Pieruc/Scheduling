package it.unicam.flowsync.planning.llm;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Legge il testo della richiesta con un LLM locale e ne estrae solo l'<b>intenzione</b>: commesse, periodo e tre
 * preferenze. Vincoli, scadenze, fermi e dati mancanti restano calcolati dal backend sul database, così l'LLM non può
 * inventare un vincolo. Un modello piccolo sbaglia i conti sulle date: il prompt gli dà un calendario già calcolato e
 * l'elenco delle commesse, e gli chiede di scegliere da lì. La richiesta può essere in italiano o in inglese: il
 * calendario dà ogni giorno in tutte e due le lingue. La risposta è vincolata a uno schema JSON; chi la usa
 * ({@code InterpretService}) la ricontrolla campo per campo e, se qualcosa non va, torna alle regole.
 */
@Component
public class LlmReader {

    private static final Logger log = LoggerFactory.getLogger(LlmReader.class);
    private static final DateTimeFormatter DAY = DateTimeFormatter.ofPattern("EEEE d MMMM yyyy", Locale.ITALIAN);
    private static final DateTimeFormatter DAY_EN = DateTimeFormatter.ofPattern("EEEE d MMMM yyyy", Locale.ENGLISH);
    private static final int CALENDAR_DAYS = 28;
    private static final java.util.Set<String> OPEN = java.util.Set.of("DRAFT", "READY");   // le pianificabili

    /** L'intenzione letta dall'LLM, prima dei controlli. {@code from}/{@code to} null se il testo non dà un periodo. */
    public record Reading(List<String> orderIds, LocalDate from, LocalDate to, boolean avoidOvertime, boolean onTime,
                          boolean fewSetups) {
    }

    /** Una commessa come la vede l'LLM: codice, stato, descrizione e cliente (per «la libreria dello Studio Ferri»). */
    public record OrderLine(String code, String status, String title, String client) {
    }

    /** L'LLM non ha risposto, o ha risposto in un formato che non si legge: si usano le regole. */
    public static class LlmFailure extends RuntimeException {
        public LlmFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final String SYSTEM = """
            Leggi una richiesta di pianificazione scritta in italiano o in inglese da un pianificatore di produzione e rispondi \
            solo con un oggetto JSON con questi campi:
            - orderIds: i codici delle commesse da pianificare, scelti SOLO dall'elenco delle commesse; una \
            commessa si può nominare anche con la descrizione o il cliente. Se la richiesta non nomina commesse \
            precise, lista vuota. Se le esclude ("tutte tranne C-103"), elenca le \
            commesse aperte che restano.
            - from, to: primo e ultimo giorno del periodo, nel formato AAAA-MM-GG, scelti SOLO dal calendario. null \
            se la richiesta non indica un periodo.
            - avoidOvertime: true se la richiesta chiede di evitare o limitare gli straordinari.
            - onTime: true se la richiesta insiste su scadenze, puntualità, ritardi o urgenza.
            - fewSetups: true se la richiesta chiede pochi cambi di setup o di attrezzaggio.
            Non aggiungere altro testo.""";

    static final Map<String, Object> SCHEMA = Map.of(
            "type", "object",
            "properties", Map.of(
                    "orderIds", Map.of("type", "array", "items", Map.of("type", "string")),
                    "from", Map.of("type", List.of("string", "null")),
                    "to", Map.of("type", List.of("string", "null")),
                    "avoidOvertime", Map.of("type", "boolean"),
                    "onTime", Map.of("type", "boolean"),
                    "fewSetups", Map.of("type", "boolean")),
            "required", List.of("orderIds", "from", "to", "avoidOvertime", "onTime", "fewSetups"),
            "additionalProperties", false);

    private final LlmProperties props;
    private final ObjectMapper json;
    private final RestClient http;

    public LlmReader(LlmProperties props, ObjectMapper json, RestClient.Builder builder) {
        this.props = props;
        this.json = json;
        if (props.enabled()) {                           // spento: nessun client, nessuna chiamata
            SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
            factory.setConnectTimeout(2000);
            factory.setReadTimeout((int) props.timeout().toMillis());
            this.http = builder.clone().baseUrl(props.baseUrl()).requestFactory(factory).build();
        } else {
            this.http = null;
        }
    }

    public boolean enabled() {
        return props.enabled();
    }

    public String model() {
        return props.model();
    }

    /** Chiede all'LLM l'intenzione del testo. Lancia {@link LlmFailure} se non risponde o la risposta non si legge. */
    public Reading read(String text, LocalDateTime now, List<OrderLine> orders) {
        if (http == null) {
            throw new IllegalStateException("LLM disabled");
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("model", props.model());
        body.put("temperature", 0);
        body.put("max_tokens", props.maxTokens());
        body.put("messages", List.of(
                Map.of("role", "system", "content", SYSTEM),
                Map.of("role", "user", "content", userMessage(text, now, orders))));
        body.put("response_format", Map.of("type", "json_schema",
                "json_schema", Map.of("name", "intenzione", "strict", true, "schema", SCHEMA)));
        long t0 = System.nanoTime();
        String raw;
        try {
            raw = http.post().uri("/chat/completions").contentType(MediaType.APPLICATION_JSON).body(body)
                    .retrieve().body(String.class);
        } catch (RestClientException e) {
            throw new LlmFailure("LLM not reachable at " + props.baseUrl() + " or no answer within " + props.timeout() + ": "
                    + e.getMessage(), e);
        }
        Reading reading = parse(raw);
        log.info("LLM {}: richiesta letta in {} ms: {}", props.model(), (System.nanoTime() - t0) / 1_000_000, reading);
        return reading;
    }

    /** Il messaggio con i dati che un modello piccolo non deve calcolare da sé: calendario e commesse. */
    static String userMessage(String text, LocalDateTime now, List<OrderLine> orders) {
        LocalDate today = now.toLocalDate();
        StringBuilder s = new StringBuilder("Oggi è ").append(today.format(DAY)).append(" (").append(today).append(").\n");
        s.append("Calendario:\n");
        for (int i = 0; i < CALENDAR_DAYS; i++) {
            LocalDate d = today.plusDays(i);
            s.append("- ").append(d).append(" ").append(d.format(DAY)).append(i == 0 ? " (oggi)" : i == 1 ? " (domani)" : "")
                    .append(" / ").append(d.format(DAY_EN)).append(i == 0 ? " (today)" : i == 1 ? " (tomorrow)" : "").append("\n");
        }
        LocalDate friday = today.with(TemporalAdjusters.nextOrSame(DayOfWeek.FRIDAY));
        LocalDate monday = today.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
        s.append("\"questa settimana\" = da ").append(today).append(" a ").append(friday.isBefore(today) ? today : friday)
                .append("; \"prossima settimana\" = da ").append(monday).append(" a ").append(monday.plusDays(4))
                .append(". In inglese: \"this week\" e \"next week\".\n");
        s.append("Commesse (codice: stato, descrizione, cliente):\n");
        orders.forEach(o -> s.append("- ").append(o.code()).append(": ")
                .append(OPEN.contains(o.status()) ? "aperta" : "non aperta (" + o.status() + ")")
                .append(o.title() == null || o.title().isBlank() ? "" : ", " + o.title())
                .append(o.client() == null || o.client().isBlank() ? "" : ", " + o.client()).append("\n"));
        s.append("\nRichiesta: «").append(text.strip()).append("»");
        return s.toString();
    }

    /** La risposta OpenAI: choices[0].message.content, un JSON (anche dentro un blocco ```json, per sicurezza). */
    Reading parse(String raw) {
        try {
            String content = json.readTree(raw).path("choices").path(0).path("message").path("content").asText("");
            content = content.strip().replaceAll("^```(?:json)?\\s*", "").replaceAll("\\s*```$", "");
            JsonNode n = json.readTree(content);
            if (n == null || !n.isObject()) {
                throw new LlmFailure("LLM answer is not a JSON object", null);
            }
            List<String> ids = new ArrayList<>();
            n.path("orderIds").forEach(id -> ids.add(id.asText().strip().toUpperCase(Locale.ROOT)));
            return new Reading(ids, date(n.path("from")), date(n.path("to")), n.path("avoidOvertime").asBoolean(false),
                    n.path("onTime").asBoolean(false), n.path("fewSetups").asBoolean(false));
        } catch (LlmFailure e) {
            throw e;
        } catch (Exception e) {
            throw new LlmFailure("LLM answer not readable: " + e.getMessage(), e);
        }
    }

    private static LocalDate date(JsonNode n) {
        if (n == null || n.isNull() || n.isMissingNode() || n.asText().isBlank()) {
            return null;
        }
        try {
            return LocalDate.parse(n.asText().strip());
        } catch (DateTimeParseException e) {
            return null;                                 // data illeggibile: il controllo la tratta come assente
        }
    }
}
