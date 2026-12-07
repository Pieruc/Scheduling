package it.unicam.flowsync.configuration.domain;

import it.unicam.flowsync.security.domain.AppUser;
import jakarta.persistence.*;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.time.Instant;

/** Manutenzione, ferie, guasto: le fasce grigie nel Gantt. Il Dispatcher non assegna nulla qui. */
@Entity
@Table(name = "unavailability")
@Getter @Setter @NoArgsConstructor
public class Unavailability {

    public enum Reason { MAINTENANCE, LEAVE, BREAKDOWN, OTHER }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "resource_id", nullable = false)
    private Resource resource;

    @Column(name = "starts_at", nullable = false)
    private Instant startsAt;

    @Column(name = "ends_at", nullable = false)
    private Instant endsAt;

    @Enumerated(EnumType.STRING)
    @JdbcTypeCode(SqlTypes.VARCHAR)
    @Column(nullable = false, length = 20)
    private Reason reason;

    @Column(length = 255)
    private String note;

    /** La richiesta di ripianificazione che ha registrato il fermo (null = inserito a mano). Solo l'id: la configurazione
     *  non dipende dal modulo di pianificazione. */
    @Column(name = "planning_request_id")
    private Long planningRequestId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "created_by", nullable = false)
    private AppUser createdBy;

    @Column(name = "created_at", nullable = false, updatable = false, insertable = false)
    private Instant createdAt;
}
