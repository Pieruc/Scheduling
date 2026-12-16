package it.unicam.flowsync.planning.ai;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

/**
 * Indirizzo e tempi del servizio AI (contratto B). {@code timeLimitMs} va nella ProblemSpec; l'attesa della
 * risposta è {@code timeLimitMs + 2 s} (contratto B.4). Nuovi tentativi ({@code retries}) a distanza di
 * {@code retryBackoff}; il circuit breaker apre al 50% di errori sulle ultime {@code breakerWindow} chiamate e riprova
 * dopo {@code breakerWait}.
 * <p>
 * {@code costObjective}: il servizio AI conosce la voce {@code cost} dell'obiettivo e il campo
 * {@code resources[].cost_per_hour} (contratto B.1). Acceso, il piano ECONOMIC chiede il piano che costa meno in euro e
 * FAST quello che finisce prima; spento (default), i pesi restano quelli di prima e la ProblemSpec non cambia, perché un
 * servizio AI che non conosce il campo rifiuta la richiesta.
 */
@ConfigurationProperties(prefix = "flowsync.ai")
public record AiProperties(String baseUrl, String serviceKey, Integer timeLimitMs, Duration connectTimeout,
                           Integer retries, Duration retryBackoff, Integer breakerWindow, Duration breakerWait,
                           Boolean costObjective) {

    public AiProperties {
        baseUrl = baseUrl == null || baseUrl.isBlank() ? "http://localhost:8000" : baseUrl;
        timeLimitMs = timeLimitMs == null ? 5000 : timeLimitMs;
        connectTimeout = connectTimeout == null ? Duration.ofSeconds(2) : connectTimeout;
        retries = retries == null ? 1 : retries;
        retryBackoff = retryBackoff == null ? Duration.ofMillis(500) : retryBackoff;
        breakerWindow = breakerWindow == null ? 20 : breakerWindow;
        breakerWait = breakerWait == null ? Duration.ofSeconds(30) : breakerWait;
        costObjective = costObjective != null && costObjective;
    }

    public Duration readTimeout() {
        return Duration.ofMillis(timeLimitMs + 2000L);
    }
}
