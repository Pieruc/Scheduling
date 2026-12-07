package it.unicam.flowsync.planning.service;

import it.unicam.flowsync.planning.service.InterpretService.Period;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.Locale;

import static org.assertj.core.api.Assertions.assertThat;

/** Il periodo letto dal testo, con "adesso" fisso: venerdì 27 novembre 2026 alle 10:41. */
class InterpretPeriodTest {

    private static final LocalDateTime NOW = LocalDateTime.of(2026, 11, 27, 10, 41);

    private static Period period(String text) {
        return InterpretService.period(text.toLowerCase(Locale.ITALIAN), NOW);
    }

    @Test
    void fromTodayToNextFridayStartsNow() {
        Period p = period("da oggi a venerdì prossimo le commesse C-101, C-102, C-103 e C-104");
        assertThat(p.start()).isEqualTo(LocalDateTime.of(2026, 11, 27, 10, 45));   // al quarto d'ora successivo
        assertThat(p.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        assertThat(p.explanation()).startsWith("Periodo letto dalla richiesta: da oggi alle 10:45 a venerdì 4 dicembre");
    }

    @Test
    void explicitDatesAndDayRanges() {
        assertThat(period("dal 1/12 al 4/12").start()).isEqualTo(LocalDateTime.of(2026, 12, 1, 8, 0));
        assertThat(period("dal 1/12 al 4/12").end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        Period range = period("pianifica dal 1 al 5 dicembre");
        assertThat(range.start()).isEqualTo(LocalDateTime.of(2026, 12, 1, 8, 0));
        assertThat(range.end()).isEqualTo(LocalDateTime.of(2026, 12, 5, 17, 0));
        // una data già passata senza anno è dell'anno prossimo
        assertThat(period("da domani fino al 10 gennaio").end()).isEqualTo(LocalDateTime.of(2027, 1, 10, 17, 0));
    }

    @Test
    void weekdaysAndEndOfWeek() {
        Period monday = period("da lunedì a mercoledì");
        assertThat(monday.start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(monday.end()).isEqualTo(LocalDateTime.of(2026, 12, 2, 17, 0));
        // domani è sabato: si parte dal primo giorno lavorativo
        assertThat(period("da domani a fine settimana prossima").start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(period("da domani a fine settimana prossima").end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        // solo la fine: si parte da adesso
        Period until = period("entro il 2 dicembre");
        assertThat(until.start()).isEqualTo(LocalDateTime.of(2026, 11, 27, 10, 45));
        assertThat(until.end()).isEqualTo(LocalDateTime.of(2026, 12, 2, 17, 0));
    }

    @Test
    void generalExpressionsStillWork() {
        Period next = period("Pianifica P-901…P-902 la prossima settimana, evita gli straordinari");
        assertThat(next.start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(next.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        assertThat(next.explanation()).startsWith("Periodo letto dalla richiesta");
        Period none = period("pianifica tutto");                 // i prossimi cinque giorni lavorativi
        assertThat(none.start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(none.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
        assertThat(none.explanation()).startsWith("Nessun periodo nella richiesta");
    }

    @Test
    void afterTheEndOfTheDayTodayMeansTheNextWorkingDay() {
        Period late = InterpretService.period("da oggi a venerdì prossimo", LocalDateTime.of(2026, 11, 27, 17, 30));
        assertThat(late.start()).isEqualTo(LocalDateTime.of(2026, 11, 30, 8, 0));
        assertThat(late.end()).isEqualTo(LocalDateTime.of(2026, 12, 4, 17, 0));
    }
}
