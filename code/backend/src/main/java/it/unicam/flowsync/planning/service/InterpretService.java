package it.unicam.flowsync.planning.service;

import it.unicam.flowsync.configuration.domain.Resource;
import it.unicam.flowsync.configuration.domain.Unavailability;
import it.unicam.flowsync.configuration.repository.UnavailabilityRepository;
import it.unicam.flowsync.orders.domain.WorkOrder;
import it.unicam.flowsync.orders.repository.WorkOrderRepository;
import it.unicam.flowsync.planning.web.PlanningDtos.InterpretResponse;
import it.unicam.flowsync.planning.web.PlanningDtos.MissingData;
import it.unicam.flowsync.planning.web.PlanningDtos.Weights;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * {@code POST /plan-requests/interpret} (contratto A.4). Per la demo è a <b>regole</b>, senza LLM: riconosce i codici
 * delle commesse (anche intervalli come "C-101…C-104" e minuscole), il periodo ({@link #period}: "da oggi a venerdì
 * prossimo", "dal 1 al 5 dicembre", "prossima settimana"…) e parole chiave sui pesi (straordinari, puntualità,
 * setup). Le commesse già pianificate entrano se la richiesta copre tutto il loro piano ({@link PlannedOrders}).
 * Propone le domande per i dati mancanti (scadenze). La risposta ha la forma del contratto, quindi un LLM potrà sostituire queste regole
 * senza cambiare il frontend.
 */
@Service
public class InterpretService {

    private static final ZoneId ZONE = ZoneId.of("Europe/Rome");
    private static final LocalTime DAY_START = LocalTime.of(8, 0);
    private static final LocalTime DAY_END = LocalTime.of(17, 0);
    private static final Pattern RANGE = Pattern.compile(
            "\\b([A-Z]{1,4})-(\\d+)\\s*(?:…|\\.\\.\\.|–|—|-|\\ba\\b|fino a)\\s*\\1-(\\d+)\\b", Pattern.CASE_INSENSITIVE);
    private static final Pattern CODE = Pattern.compile("\\b[A-Z]{1,4}-\\d+\\b", Pattern.CASE_INSENSITIVE);

    // periodo: "da oggi a venerdì prossimo", "dal 1/12 al 4/12", "dal 1 al 5 dicembre", "entro il 10 dicembre"
    private static final String DAY_NAMES = "lunedì|lunedi|martedì|martedi|mercoledì|mercoledi|giovedì|giovedi|venerdì|venerdi|sabato|domenica";
    private static final String MONTHS = "gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre";
    private static final String WHEN = "(oggi|domani|dopodomani|(?:" + DAY_NAMES + ")(?:\\s+prossim[oa])?"
            + "|\\d{1,2}/\\d{1,2}(?:/\\d{2,4})?|\\d{1,2}\\s+(?:" + MONTHS + ")(?:\\s+\\d{4})?"
            + "|fine\\s+(?:della\\s+)?settimana(?:\\s+prossima)?|fine\\s+(?:del\\s+)?mese)";
    private static final Pattern FROM = Pattern.compile(
            "\\b(?:a partire da|a partire dal|da|dal|dalla)\\s+(?:il\\s+|l')?" + WHEN, Pattern.UNICODE_CHARACTER_CLASS);
    private static final Pattern TO = Pattern.compile(
            "\\b(?:fino a|fino al|entro il|entro la|entro|a|al|alla)\\s+(?:il\\s+)?" + WHEN, Pattern.UNICODE_CHARACTER_CLASS);
    private static final Pattern DAY_RANGE = Pattern.compile(
            "\\bdal\\s+(\\d{1,2})\\s+al\\s+(\\d{1,2})\\s+(" + MONTHS + ")(?:\\s+(\\d{4}))?", Pattern.UNICODE_CHARACTER_CLASS);
    private static final List<String> MONTH_LIST = List.of(MONTHS.split("\\|"));
    private static final DateTimeFormatter WHEN_TEXT = DateTimeFormatter.ofPattern("EEEE d MMMM", Locale.ITALIAN);
    private static final DateTimeFormatter DAY = DateTimeFormatter.ofPattern("EEE d MMM", Locale.ITALIAN);
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("H:mm", Locale.ITALIAN);

    private final WorkOrderRepository orders;
    private final UnavailabilityRepository unavailabilities;
    private final PlannedOrders planned;
    private final Clock clock;

    @Autowired
    public InterpretService(WorkOrderRepository orders, UnavailabilityRepository unavailabilities, PlannedOrders planned) {
        this(orders, unavailabilities, planned, Clock.system(ZONE));
    }

    InterpretService(WorkOrderRepository orders, UnavailabilityRepository unavailabilities, PlannedOrders planned,
                     Clock clock) {
        this.orders = orders;
        this.unavailabilities = unavailabilities;
        this.planned = planned;
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public InterpretResponse interpret(String text) {
        String lower = text.toLowerCase(Locale.ITALIAN);
        Map<String, WorkOrder> all = new LinkedHashMap<>();
        orders.findAllByOrderByCodeAsc().forEach(o -> all.put(o.getCode(), o));

        Set<String> mentioned = codesIn(text);
        List<String> preferences = new ArrayList<>();
        List<String> notes = new ArrayList<>();
        List<WorkOrder> candidates = new ArrayList<>();
        for (String code : mentioned) {
            if (all.containsKey(code)) {
                candidates.add(all.get(code));
            } else {
                preferences.add("Commessa " + code + " non trovata: esclusa");
            }
        }
        if (mentioned.isEmpty()) {                       // nessun codice: tutte le commesse aperte con un grafo
            all.values().stream().filter(o -> o.getStatus() == WorkOrder.Status.DRAFT || o.getStatus() == WorkOrder.Status.READY)
                    .filter(o -> !o.getActivities().isEmpty()).forEach(candidates::add);
        }
        // le commesse già pianificate entrano se la richiesta copre tutto il loro piano: quel piano verrà sostituito
        List<WorkOrder> selected = new ArrayList<>();
        Set<String> replaced = new LinkedHashSet<>();
        for (WorkOrder o : candidates) {
            PlannedOrders.Problem problem = planned.problem(o, candidates);
            if (problem != null) {
                preferences.add(problem.italian());
            } else {
                selected.add(o);
                if (o.getStatus() == WorkOrder.Status.PLANNED) {
                    String planId = planned.approvedPlanOf(o);
                    if (planId != null) {
                        replaced.add(planId);
                    }
                }
            }
        }
        // periodo e sostituzioni vanno tra le preferenze, dove il frontend mostra già le commesse escluse;
        // weightNotes resta per le spiegazioni dei pesi
        replaced.forEach(planId -> preferences.add("Le commesse di " + planId + " sono già pianificate: se approvi il nuovo "
                + "piano, " + planId + " viene sostituito."));

        Period period = period(lower, LocalDateTime.now(clock));
        OffsetDateTime horizonStart = period.start().atZone(ZONE).toOffsetDateTime();
        OffsetDateTime horizonEnd = period.end().atZone(ZONE).toOffsetDateTime();
        if (period.explanation() != null) {
            preferences.add(0, period.explanation());
        }

        // pesi: si parte dal profilo di dominio della prima commessa, poi le parole chiave
        int punctuality = 5;
        int overtime = 5;
        int setup = 3;
        if (!selected.isEmpty() && selected.get(0).getProfile() != null) {
            Map<String, Double> w = selected.get(0).getProfile().getDefaultWeights();
            punctuality = scaled(w.get("weightedTardiness"), punctuality);
            setup = scaled(w.get("setup"), setup);
        }
        if (lower.contains("straordinar")) {
            overtime = 8;
            preferences.add("Evitare gli straordinari");
            notes.add("“Evitare straordinari” è salito a 8 perché lo hai scritto nella richiesta.");
        }
        if (lower.matches("(?s).*(puntual|in tempo|scadenz|ritard|urgent).*")) {
            punctuality = 9;
            preferences.add("Rispettare le scadenze");
            notes.add("“Puntualità” è salita a 9 perché la richiesta parla di scadenze o ritardi.");
        }
        if (lower.matches("(?s).*(setup|cambi|attrezzaggi).*")) {
            setup = 7;
            preferences.add("Ridurre i cambi di setup");
            notes.add("“Setup” è salito a 7 perché la richiesta chiede pochi cambi.");
        }

        List<String> hard = new ArrayList<>();
        List<MissingData> missing = new ArrayList<>();
        Set<Resource> resources = new LinkedHashSet<>();
        for (WorkOrder o : selected) {
            if (o.getDueAt() != null) {
                hard.add(o.getCode() + " entro " + o.getDueAt().atZone(ZONE).format(DAY));
            } else {
                missing.add(new MissingData("due-" + o.getCode(), "DUE_DATE", o.getCode(),
                        o.getCode() + " non ha una scadenza. Quando va consegnata?", null));
            }
            o.getActivities().forEach(a -> a.getModes().forEach(m -> resources.add(m.getResource())));
        }
        if (!resources.isEmpty()) {
            for (Unavailability u : unavailabilities.findOverlapping(resources, horizonStart.toInstant(), horizonEnd.toInstant())) {
                hard.add(u.getResource().getName() + ": " + PlanningContextFactory.reasonLabel(u).toLowerCase(Locale.ITALIAN)
                        + " " + u.getStartsAt().atZone(ZONE).format(DAY) + ", " + u.getStartsAt().atZone(ZONE).format(TIME)
                        + " – " + u.getEndsAt().atZone(ZONE).format(TIME));
            }
        }

        return new InterpretResponse(horizonStart, horizonEnd, selected.stream().map(WorkOrder::getCode).toList(), hard,
                preferences, new Weights(punctuality, overtime, setup), notes, missing);
    }

    /** Il periodo della richiesta: inizio, fine e, se letto dal testo, la spiegazione per il pianificatore. */
    record Period(LocalDateTime start, LocalDateTime end, String explanation) {
    }

    /**
     * Periodo dal testo. Riconosce un inizio ("da oggi", "da lunedì", "dal 3/12", "dal 3 dicembre"), una fine ("a
     * venerdì prossimo", "fino al 10/12", "entro il 10 dicembre", "a fine settimana") e le espressioni generali
     * ("prossima settimana", "questa settimana", "domani"). "Venerdì prossimo" è il primo venerdì dopo oggi. Se
     * l'inizio è oggi il periodo parte da adesso (al quarto d'ora successivo); dopo le 17 dal giorno lavorativo dopo.
     */
    static Period period(String lower, LocalDateTime now) {
        LocalDate today = now.toLocalDate();
        LocalDate from = null;
        LocalDate to = null;
        Matcher range = DAY_RANGE.matcher(lower);
        Matcher f = FROM.matcher(lower);
        if (range.find()) {
            int month = MONTH_LIST.indexOf(range.group(3)) + 1;
            from = dated(Integer.parseInt(range.group(1)), month, range.group(4), today);
            to = dated(Integer.parseInt(range.group(2)), month, range.group(4), today);
        } else {
            int after = 0;
            if (f.find()) {
                from = resolve(f.group(1), today, today);
                after = f.end();
            }
            Matcher t = TO.matcher(lower);
            if (t.find(after)) {
                to = resolve(t.group(1), from != null ? from : today, today);
            }
        }
        boolean fromText = from != null || to != null;
        if (!fromText) {
            fromText = true;
            if (lower.contains("prossima settimana") || lower.contains("settimana prossima")) {
                from = today.with(TemporalAdjusters.next(DayOfWeek.MONDAY));
                to = from.plusDays(4);
            } else if (lower.contains("questa settimana")) {
                from = today;
                to = today.with(TemporalAdjusters.nextOrSame(DayOfWeek.FRIDAY));
            } else {                                     // niente nel testo: i prossimi cinque giorni lavorativi
                fromText = false;
                from = nextWorkingDay(today);
                to = plusWorkingDays(from, 4);
            }
        } else {
            if (from == null) {
                from = today;
            }
            if (to == null) {
                to = plusWorkingDays(from, 4);
            }
        }
        if (from.getDayOfWeek() == DayOfWeek.SATURDAY || from.getDayOfWeek() == DayOfWeek.SUNDAY) {
            from = nextWorkingDay(from);
        }
        LocalDateTime start = from.atTime(DAY_START);
        if (from.equals(today) && now.toLocalTime().isAfter(DAY_START)) {
            int minutes = now.getHour() * 60 + now.getMinute() + (now.getSecond() > 0 || now.getNano() > 0 ? 1 : 0);
            int quarter = (minutes + 14) / 15 * 15;
            if (quarter >= DAY_END.getHour() * 60 + DAY_END.getMinute()) {
                from = nextWorkingDay(today);
                start = from.atTime(DAY_START);
            } else {
                start = today.atTime(quarter / 60, quarter % 60);
            }
        }
        if (to.isBefore(from)) {
            to = from;
        }
        LocalDateTime end = to.atTime(DAY_END);
        String explanation = (fromText ? "Periodo letto dalla richiesta: da " : "Nessun periodo nella richiesta: propongo da ")
                + (start.toLocalDate().equals(today) ? "oggi alle " + start.toLocalTime().format(TIME)
                : start.toLocalDate().format(WHEN_TEXT)) + " a " + to.format(WHEN_TEXT) + ".";
        return new Period(start, end, explanation);
    }

    private static LocalDate resolve(String when, LocalDate reference, LocalDate today) {
        String w = when.trim().replaceAll("\\s+", " ");
        switch (w) {
            case "oggi":
                return today;
            case "domani":
                return today.plusDays(1);
            case "dopodomani":
                return today.plusDays(2);
            default:
                break;
        }
        if (w.startsWith("fine")) {
            if (w.contains("mese")) {
                LocalDate last = reference.with(TemporalAdjusters.lastDayOfMonth());
                while (last.getDayOfWeek() == DayOfWeek.SATURDAY || last.getDayOfWeek() == DayOfWeek.SUNDAY) {
                    last = last.minusDays(1);
                }
                return last;
            }
            LocalDate base = w.contains("prossima") ? today.with(TemporalAdjusters.next(DayOfWeek.MONDAY)) : reference;
            return base.with(TemporalAdjusters.nextOrSame(DayOfWeek.FRIDAY));
        }
        Matcher numeric = Pattern.compile("(\\d{1,2})/(\\d{1,2})(?:/(\\d{2,4}))?").matcher(w);
        if (numeric.matches()) {
            return dated(Integer.parseInt(numeric.group(1)), Integer.parseInt(numeric.group(2)), numeric.group(3), today);
        }
        Matcher named = Pattern.compile("(\\d{1,2}) (" + MONTHS + ")(?: (\\d{4}))?").matcher(w);
        if (named.matches()) {
            return dated(Integer.parseInt(named.group(1)), MONTH_LIST.indexOf(named.group(2)) + 1, named.group(3), today);
        }
        DayOfWeek day = switch (w.substring(0, 3)) {
            case "lun" -> DayOfWeek.MONDAY;
            case "mar" -> DayOfWeek.TUESDAY;
            case "mer" -> DayOfWeek.WEDNESDAY;
            case "gio" -> DayOfWeek.THURSDAY;
            case "ven" -> DayOfWeek.FRIDAY;
            case "sab" -> DayOfWeek.SATURDAY;
            default -> DayOfWeek.SUNDAY;
        };
        return w.contains("prossim") ? today.with(TemporalAdjusters.next(day))
                : reference.with(TemporalAdjusters.nextOrSame(day));
    }

    /** Giorno e mese senza anno: quest'anno, o il prossimo se la data è già passata. */
    private static LocalDate dated(int day, int month, String year, LocalDate today) {
        try {
            if (year != null) {
                int y = Integer.parseInt(year);
                return LocalDate.of(y < 100 ? 2000 + y : y, month, day);
            }
            LocalDate d = LocalDate.of(today.getYear(), month, day);
            return d.isBefore(today) ? d.plusYears(1) : d;
        } catch (java.time.DateTimeException e) {
            return today;
        }
    }

    /** Codici citati nel testo, nell'ordine; gli intervalli "C-101…C-104" diventano C-101, C-102, C-103, C-104. */
    static Set<String> codesIn(String text) {
        Set<String> out = new LinkedHashSet<>();
        Matcher range = RANGE.matcher(text);
        StringBuilder rest = new StringBuilder();
        int last = 0;
        while (range.find()) {
            String prefix = range.group(1).toUpperCase(Locale.ROOT);
            int a = Integer.parseInt(range.group(2));
            int b = Integer.parseInt(range.group(3));
            int width = range.group(2).length();
            if (b >= a && b - a <= 50) {
                for (int n = a; n <= b; n++) {
                    out.add(prefix + "-" + String.format("%0" + width + "d", n));
                }
                rest.append(text, last, range.start()).append(' ');
                last = range.end();
            }
        }
        rest.append(text.substring(last));
        Matcher single = CODE.matcher(rest);
        while (single.find()) {
            out.add(single.group().toUpperCase(Locale.ROOT));
        }
        return out;
    }

    private static LocalDate plusWorkingDays(LocalDate d, int days) {
        LocalDate out = d;
        for (int i = 0; i < days; i++) {
            out = nextWorkingDay(out);
        }
        return out;
    }

    private static LocalDate nextWorkingDay(LocalDate d) {
        LocalDate next = d.plusDays(1);
        while (next.getDayOfWeek() == DayOfWeek.SATURDAY || next.getDayOfWeek() == DayOfWeek.SUNDAY) {
            next = next.plusDays(1);
        }
        return next;
    }

    private static int scaled(Double weight, int fallback) {
        return weight == null ? fallback : (int) Math.max(0, Math.min(10, Math.round(weight * 10)));
    }
}
