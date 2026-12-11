package it.unicam.flowsync.planning.service;

import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** FR-28: le stime di M1 lette da {@code context_adjustments} (contratto B.2). */
class EstimatesOfTest {

    private static Map<String, Object> assignment(String id, int mode) {
        return Map.of("activity_id", id, "mode_index", mode, "resource_ids", List.of("QC"), "start_min", 0, "end_min", 60);
    }

    @Test
    void onlyM1EstimatesOfTheChosenModeAreKept() {
        Map<String, Object> defaultEstimate = new HashMap<>(Map.of("activity_id", "C", "mode_index", 0,
                "field", "duration_min", "value", 60, "source", "DEFAULT_ESTIMATE"));
        defaultEstimate.put("uncertainty", null);
        Map<String, Object> result = Map.of(
                "assignments", List.of(assignment("A", 0), assignment("B", 1), assignment("C", 0)),
                "context_adjustments", List.of(
                        Map.of("activity_id", "A", "mode_index", 0, "field", "duration_min", "value", 60,
                                "source", "M1_ESTIMATE", "uncertainty", 17, "low", 44.6, "high", 79.2),
                        Map.of("activity_id", "B", "mode_index", 0, "field", "duration_min", "value", 30,
                                "source", "M1_ESTIMATE", "uncertainty", 5, "low", 25, "high", 35),
                        defaultEstimate));

        Map<String, PlanAssembler.Range> estimates = PlanAssembler.estimatesOf(result);

        assertThat(estimates).containsOnlyKeys("A");                   // B: altro modo; C: stima di default
        assertThat(estimates.get("A")).isEqualTo(new PlanAssembler.Range(45, 79));
    }

    @Test
    void aResultWithoutAdjustmentsGivesNoEstimates() {
        assertThat(PlanAssembler.estimatesOf(Map.of("assignments", List.of(assignment("A", 0))))).isEmpty();
    }
}
