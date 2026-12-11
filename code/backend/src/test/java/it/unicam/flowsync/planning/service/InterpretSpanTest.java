package it.unicam.flowsync.planning.service;

import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.assertj.core.api.Assertions.assertThat;

class InterpretSpanTest {

    @Test
    void aDowntimeWithinOneDayShowsTheDayOnce() {
        assertThat(InterpretService.span(Instant.parse("2026-12-15T07:00:00Z"), Instant.parse("2026-12-15T16:00:00Z")))
                .isEqualTo("mar 15 dic, 8:00 – 17:00");
    }

    @Test
    void aDowntimeOverSeveralDaysShowsTheEndDay() {
        // prima del 10/12/2026 si leggeva "gio 10 dic, 17:41 – 17:00", come se finisse prima di cominciare
        assertThat(InterpretService.span(Instant.parse("2026-12-10T16:41:00Z"), Instant.parse("2026-12-18T16:00:00Z")))
                .isEqualTo("gio 10 dic, 17:41 – ven 18 dic, 17:00");
    }
}
