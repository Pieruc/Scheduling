package it.unicam.flowsync.planning.service;

import it.unicam.flowsync.planning.domain.PlanningRequest;
import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

class BaselinesWithKpisTest {

    @Test
    void aRuleWithoutAPlanIsNotReturned() {
        // ripianificazione del 10/12/2026 dopo un guasto al laser: EDD non trova un piano e arrivava con kpis null
        Map<String, Object> atc = new HashMap<>(Map.of("solver", "ATC", "kpis", Map.of("makespanMin", 3200)));
        Map<String, Object> edd = new HashMap<>();
        edd.put("solver", "EDD");
        edd.put("kpis", null);
        PlanningRequest r = new PlanningRequest();
        r.setBaselines(List.of(atc, edd));

        assertThat(PlanningService.baselinesWithKpis(r)).extracting(b -> b.get("solver")).containsExactly("ATC");
    }

    @Test
    void noBaselinesGivesAnEmptyList() {
        assertThat(PlanningService.baselinesWithKpis(new PlanningRequest())).isEmpty();
    }
}
