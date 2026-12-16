package it.unicam.flowsync.planning.llm;

import com.fasterxml.jackson.databind.ObjectMapper;
import it.unicam.flowsync.planning.llm.LlmReader.LlmFailure;
import it.unicam.flowsync.planning.llm.LlmReader.OrderLine;
import it.unicam.flowsync.planning.llm.LlmReader.Reading;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class LlmReaderTest {

    private static LlmReader reader(boolean enabled) {
        return new LlmReader(new LlmProperties(enabled, null, null, null, null), new ObjectMapper(), RestClient.builder());
    }

    private static String answer(String content) throws Exception {
        return new ObjectMapper().writeValueAsString(java.util.Map.of("choices",
                List.of(java.util.Map.of("message", java.util.Map.of("content", content)))));
    }

    @Test
    void switchedOffItNeverCalls() {
        LlmReader off = reader(false);
        assertThat(off.enabled()).isFalse();
        assertThatThrownBy(() -> off.read("x", LocalDateTime.now(), List.of())).isInstanceOf(IllegalStateException.class);
    }

    @Test
    void readsTheJsonAlsoInsideACodeBlock() throws Exception {
        Reading r = reader(false).parse(answer("```json\n{\"orderIds\":[\"c-101\"],\"from\":\"2026-12-14\",\"to\":null,"
                + "\"avoidOvertime\":true,\"onTime\":false,\"fewSetups\":true}\n```"));
        assertThat(r.orderIds()).containsExactly("C-101");
        assertThat(r.from()).isEqualTo(LocalDate.of(2026, 12, 14));
        assertThat(r.to()).isNull();
        assertThat(r.avoidOvertime()).isTrue();
        assertThat(r.fewSetups()).isTrue();
    }

    @Test
    void anUnreadableAnswerIsAFailure() throws Exception {
        assertThatThrownBy(() -> reader(false).parse(answer("Ecco il piano!"))).isInstanceOf(LlmFailure.class);
        assertThatThrownBy(() -> reader(false).parse("<html>")).isInstanceOf(LlmFailure.class);
    }

    @Test
    void theMessageCarriesAReadyCalendar() {
        String m = LlmReader.userMessage("Pianifica C-101", LocalDateTime.of(2026, 12, 10, 18, 0),
                List.of(new OrderLine("C-101", "READY", "Staffe", "Officine Rossi")));
        assertThat(m).contains("Oggi è giovedì 10 dicembre 2026 (2026-12-10)",
                "2026-12-11 venerdì 11 dicembre 2026 (domani) / Friday 11 December 2026 (tomorrow)",
                "\"prossima settimana\" = da 2026-12-14 a 2026-12-18", "- C-101: aperta, Staffe, Officine Rossi", "Richiesta: «Pianifica C-101»");
    }
}
