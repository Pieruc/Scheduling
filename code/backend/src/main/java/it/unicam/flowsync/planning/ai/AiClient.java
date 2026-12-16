package it.unicam.flowsync.planning.ai;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import java.net.SocketTimeoutException;
import java.net.http.HttpTimeoutException;
import java.util.Map;

/**
 * Client del servizio AI (contratto B): {@code POST /optimize} con la ProblemSpec in snake_case, così com'è.
 * <p>
 * Comportamento del contratto B.4: attesa = time_limit + 2 s; nuovo tentativo, dopo {@code retryBackoff}, solo su 503
 * e sui timeout (lo stesso {@code request_id} rende il retry idempotente), mai sui 4xx né sugli altri errori. Il
 * circuit breaker di Resilience4j conta ogni chiamata a {@code /optimize} (con i suoi tentativi) come una: apre al 50%
 * di errori sulle ultime {@code breakerWindow} chiamate; aperto, le chiamate falliscono subito con
 * {@link AiUnavailableException} (richiesta FAILED, audit {@code AI_UNAVAILABLE}) e dopo {@code breakerWait} una
 * chiamata di prova decide se richiuderlo. I 4xx ({@link AiRejectedException}) non contano come errori del servizio.
 */
@Component
public class AiClient {

    private static final Logger LOG = LoggerFactory.getLogger(AiClient.class);
    private static final ParameterizedTypeReference<Map<String, Object>> JSON_OBJECT = new ParameterizedTypeReference<>() {
    };

    private final RestClient http;
    private final RestClient healthHttp;
    private final AiProperties props;
    private final CircuitBreaker breaker;

    public AiClient(RestClient.Builder builder, AiProperties props) {
        this.props = props;
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(props.connectTimeout());
        factory.setReadTimeout(props.readTimeout());
        this.http = builder.baseUrl(props.baseUrl())
                .requestFactory(factory)
                .defaultHeaders(h -> {
                    if (props.serviceKey() != null && !props.serviceKey().isBlank()) {
                        h.set("X-Service-Key", props.serviceKey());
                    }
                })
                .build();
        SimpleClientHttpRequestFactory quick = new SimpleClientHttpRequestFactory();
        quick.setConnectTimeout(java.time.Duration.ofSeconds(1));
        quick.setReadTimeout(java.time.Duration.ofSeconds(2));
        this.healthHttp = builder.requestFactory(quick).build();
        this.breaker = CircuitBreaker.of("ai-service", CircuitBreakerConfig.custom()
                .slidingWindowType(CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
                .slidingWindowSize(props.breakerWindow())
                .minimumNumberOfCalls(props.breakerWindow())
                .failureRateThreshold(50)
                .waitDurationInOpenState(props.breakerWait())
                .permittedNumberOfCallsInHalfOpenState(1)
                .recordExceptions(AiUnavailableException.class)
                .ignoreExceptions(AiRejectedException.class)
                .build());
        this.breaker.getEventPublisher().onStateTransition(e -> LOG.warn("AI service circuit breaker: {}",
                e.getStateTransition()));
    }

    /** Stato del circuit breaker (CLOSED, OPEN, HALF_OPEN): per i test e per i log. */
    public CircuitBreaker.State circuitState() {
        return breaker.getState();
    }

    public int timeLimitMs() {
        return props.timeLimitMs();
    }

    /** Vedi {@link AiProperties}: il servizio AI sa ottimizzare il costo in euro. */
    public boolean costObjective() {
        return props.costObjective();
    }

    /**
     * {@code GET /health} del servizio AI (contratto B.3); null se non risponde. Usa un'attesa breve: serve alla
     * pagina sullo stato dei modelli, che non deve bloccarsi se il servizio è spento.
     */
    public Map<String, Object> health() {
        try {
            return healthHttp.get().uri("/health").retrieve().body(JSON_OBJECT);
        } catch (RuntimeException e) {
            LOG.warn("AI service health check failed: {}", e.getMessage());
            return null;
        }
    }

    /** ProblemSpec -> PlanResult (mappe JSON con le chiavi del contratto B). */
    public Map<String, Object> optimize(Map<String, Object> spec) {
        try {
            return breaker.executeSupplier(() -> optimizeWithRetries(spec));
        } catch (CallNotPermittedException e) {
            throw new AiUnavailableException("The AI service failed too often: circuit breaker open, next try after "
                    + props.breakerWait().toSeconds() + " s", e);
        }
    }

    private Map<String, Object> optimizeWithRetries(Map<String, Object> spec) {
        RuntimeException last = null;
        for (int attempt = 0; attempt <= props.retries(); attempt++) {
            if (attempt > 0) {
                pause();
            }
            try {
                return http.post().uri("/optimize")
                        .contentType(MediaType.APPLICATION_JSON)
                        .body(spec)
                        .retrieve()
                        .body(JSON_OBJECT);
            } catch (HttpClientErrorException e) {
                throw new AiRejectedException(e.getStatusCode().value(), e.getResponseBodyAsString());
            } catch (HttpServerErrorException e) {
                last = e;
                LOG.warn("AI service call {} failed: {}", attempt + 1, e.getMessage());
                if (e.getStatusCode().value() != 503) {
                    break;                                              // solo 503 è temporaneo (contratto B.4)
                }
            } catch (ResourceAccessException e) {
                last = e;
                LOG.warn("AI service call {} failed: {}", attempt + 1, e.getMessage());
                if (!isTimeout(e)) {
                    break;                                              // servizio spento: riprovare non serve
                }
            }
        }
        throw new AiUnavailableException("The AI service at " + props.baseUrl() + " is not reachable", last);
    }

    private void pause() {
        try {
            Thread.sleep(props.retryBackoff().toMillis());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new AiUnavailableException("Interrupted while waiting to retry the AI service", e);
        }
    }

    static boolean isTimeout(Throwable e) {
        for (Throwable c = e; c != null; c = c.getCause()) {
            if (c instanceof SocketTimeoutException || c instanceof HttpTimeoutException) {
                return true;
            }
        }
        return false;
    }
}
