package it.unicam.flowsync.planning.service;

import it.unicam.flowsync.planning.service.InterpretService.Period;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.Locale;

import static org.assertj.core.api.Assertions.assertThat;

/** Richieste in inglese lette con le regole, con "adesso" fisso: venerdì 27 novembre 2026 alle 10:41. */
class InterpretEnglishTest {

    private static final LocalDateTime NOW = LocalDateTime.of(2026, 11, 27, 10, 41);

    private static Period period(String text) {
        return InterpretService.period(text.toLowerCase(Locale.ITALIAN), NOW);
    }

    @Test
    void englishTimeExpressionsBecomeTheItalianOnes() {
        assertThat(InterpretService.fromEnglish("from tuesday to next friday"))
                .isEqualTo("da martedì a venerdì prossimo");
        assertThat(InterpretService.fromEnglish("by december 18th")).isEqualTo("entro 18 dicembre");
        assertThat(InterpretService.fromEnglish("from 15 to 17 december")).isEqualTo("dal 15 al 17 dicembre");
        assertThat(InterpretService.fromEnglish("december 15-17, 2026")).isEqualTo("dal 15 al 17 dicembre 2026");
        assertThat(InterpretService.fromEnglish("until the end of the month")).isEqualTo("fino a fine mese");
        // il testo italiano non cambia
        assertThat(InterpretService.fromEnglish("da oggi a venerdì prossimo le commesse c-101 e c-102"))
                .isEqualTo("da oggi a venerdì prossimo le commesse c-101 e c-102");
    }

    @Test
    void fromTodayToNextFridayStartsNow() {
        Period p = period("Plan orders C-101 and C-102 from today to next Friday");
        assertThat(p.start()).isEqualTo(LocalDateTime.of(2026, 11, 27, 10, 45));
        assertThat(p.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        assertThat(p.explanation()).startsWith("Periodo letto dalla richiesta");
    }

    @Test
    void datesAndDayRanges() {
        Period dates = period("Schedule from December 1st to December 4th");
        assertThat(dates.start()).isEqualTo(LocalDateTime.of(2026, 12, 1, 8, 0));
        assertThat(dates.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        Period range = period("plan from 1 to 5 December");
        assertThat(range.start()).isEqualTo(LocalDateTime.of(2026, 12, 1, 8, 0));
        assertThat(range.end()).isEqualTo(LocalDateTime.of(2026, 12, 5, 17, 0));
        assertThat(period("December 1-5").end()).isEqualTo(LocalDateTime.of(2026, 12, 5, 17, 0));
        // una data già passata senza anno è dell'anno prossimo
        assertThat(period("from tomorrow until January 10").end()).isEqualTo(LocalDateTime.of(2027, 1, 10, 17, 0));
    }

    @Test
    void weekdaysWeeksAndDeadlines() {
        Period monday = period("from Monday to Wednesday");
        assertThat(monday.start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(monday.end()).isEqualTo(LocalDateTime.of(2026, 12, 2, 17, 0));
        assertThat(period("from tomorrow to the end of next week").end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        Period by = period("C-101 must be done by December 2nd");
        assertThat(by.start()).isEqualTo(LocalDateTime.of(2026, 11, 27, 10, 45));
        assertThat(by.end()).isEqualTo(LocalDateTime.of(2026, 12, 2, 17, 0));
        Period next = period("Plan everything next week");
        assertThat(next.start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(next.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
    }

    @Test
    void codeRangesInEnglish() {
        assertThat(InterpretService.codesIn("Plan C-101 to C-103 and C-110"))
                .containsExactly("C-101", "C-102", "C-103", "C-110");
        assertThat(InterpretService.codesIn("orders C-105 through C-106")).containsExactly("C-105", "C-106");
    }
}
