package it.unicam.flowsync.planning.service;

import it.unicam.flowsync.orders.domain.WorkOrder;
import it.unicam.flowsync.planning.domain.Plan;
import it.unicam.flowsync.planning.repository.PlanRepository;
import org.springframework.stereotype.Component;

import java.util.Collection;
import java.util.List;

/**
 * Quando una commessa può entrare in una nuova richiesta di pianificazione.
 * <ul>
 *   <li>Aperta (DRAFT, READY): sempre.</li>
 *   <li>PLANNED, in un piano approvato: solo se la richiesta contiene <b>tutte</b> le commesse di quel piano, perché
 *       approvando il nuovo piano quello vecchio viene sostituito e nessuna commessa deve restare senza piano.</li>
 *   <li>In un piano in esecuzione, o già iniziata, finita, annullata: no; per un piano in corso c'è la
 *       ripianificazione, che congela le attività iniziate.</li>
 * </ul>
 */
@Component
public class PlannedOrders {

    static final List<Plan.Status> ACTIVE = List.of(Plan.Status.APPROVED, Plan.Status.EXECUTING);

    /** Perché una commessa non può entrare nella richiesta. */
    public record Problem(String code, WorkOrder order, String planId, List<String> missing) {

        /** Messaggio in inglese, come gli altri errori dell'API (il frontend li traduce dal codice). */
        public String message() {
            return switch (code) {
                case "ORDER_IN_EXECUTION" -> "Order " + order.getCode() + " is in " + planId
                        + ", which is being executed: reschedule " + planId + " instead";
                case "PLAN_NOT_COVERED" -> "Order " + order.getCode() + " is in " + planId + " together with "
                        + String.join(", ", missing) + ": add them to the request or reschedule " + planId;
                default -> "Order " + order.getCode() + " is " + order.getStatus() + " and cannot be planned again";
            };
        }

        /** La stessa cosa in italiano, per le note dell'interpretazione. */
        public String italian() {
            return switch (code) {
                case "ORDER_IN_EXECUTION" -> "Commessa " + order.getCode() + " esclusa: è in " + planId
                        + ", già in esecuzione. Usa «Ripianifica» su quel piano";
                case "PLAN_NOT_COVERED" -> "Commessa " + order.getCode() + " esclusa: è in " + planId + " insieme a "
                        + String.join(", ", missing) + ". Aggiungi anche quelle o ripianifica " + planId;
                default -> "Commessa " + order.getCode() + " esclusa: non è più pianificabile (" + order.getStatus() + ")";
            };
        }
    }

    private final PlanRepository plans;

    public PlannedOrders(PlanRepository plans) {
        this.plans = plans;
    }

    /** I piani approvati o in esecuzione che contengono almeno una delle commesse. */
    public List<Plan> activePlansWith(Collection<WorkOrder> orders) {
        return orders.isEmpty() ? List.of() : plans.findWithOrders(ACTIVE, orders);
    }

    /** @return null se {@code order} può entrare in una richiesta con le commesse {@code selection} */
    public Problem problem(WorkOrder order, Collection<WorkOrder> selection) {
        return switch (order.getStatus()) {
            case DRAFT, READY -> null;
            case PLANNED -> {
                for (Plan plan : activePlansWith(List.of(order))) {
                    String planId = PlanAssembler.planId(plan.getId());
                    if (plan.getStatus() == Plan.Status.EXECUTING) {
                        yield new Problem("ORDER_IN_EXECUTION", order, planId, List.of());
                    }
                    List<String> missing = missing(plan, selection);
                    if (!missing.isEmpty()) {
                        yield new Problem("PLAN_NOT_COVERED", order, planId, missing);
                    }
                }
                yield null;
            }
            default -> new Problem("ORDER_NOT_OPEN", order, null, List.of());
        };
    }

    /** Il piano approvato che contiene la commessa (per le note), o null. */
    public String approvedPlanOf(WorkOrder order) {
        return activePlansWith(List.of(order)).stream().filter(p -> p.getStatus() == Plan.Status.APPROVED)
                .findFirst().map(p -> PlanAssembler.planId(p.getId())).orElse(null);
    }

    /** Commesse del piano che non sono nella selezione, in ordine di codice. */
    static List<String> missing(Plan plan, Collection<WorkOrder> selection) {
        return plan.getRequest().getWorkOrders().stream().filter(o -> !selection.contains(o))
                .map(WorkOrder::getCode).sorted().toList();
    }
}
