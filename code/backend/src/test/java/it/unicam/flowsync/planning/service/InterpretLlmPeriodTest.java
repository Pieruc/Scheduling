package it.unicam.flowsync.planning.service;

import org.junit.jupiter.api.Test;

import java.time.LocalDate;

import static org.assertj.core.api.Assertions.assertThat;

class InterpretLlmPeriodTest {

    private static final LocalDate TODAY = LocalDate.of(2026, 12, 10);

    @Test
    void anLlmPeriodIsUsedOnlyIfItMakesSense() {
        assertThat(InterpretService.sensible(TODAY.plusDays(4), TODAY.plusDays(8), TODAY)).isTrue();
        assertThat(InterpretService.sensible(TODAY, TODAY, TODAY)).isTrue();
        assertThat(InterpretService.sensible(TODAY.minusDays(1), TODAY.plusDays(3), TODAY)).isFalse();   // nel passato
        assertThat(InterpretService.sensible(TODAY.plusDays(5), TODAY.plusDays(4), TODAY)).isFalse();    // rovesciato
        assertThat(InterpretService.sensible(TODAY, TODAY.plusMonths(3), TODAY)).isFalse();              // troppo lungo
        assertThat(InterpretService.sensible(null, TODAY, TODAY)).isFalse();
    }
}
