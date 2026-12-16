package it.unicam.flowsync.planning.ai;

import com.sun.net.httpserver.HttpServer;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** Contratto B.4: nuovi tentativi solo su 503 e timeout, circuit breaker al 50% di errori. */
class AiClientTest {

    private static final int WINDOW = 4;
    private static final Duration WAIT = Duration.ofMillis(300);

    private HttpServer server;
    private final ConcurrentLinkedQueue<Integer> statuses = new ConcurrentLinkedQueue<>();
    private volatile int otherwise = 200;
    private final AtomicInteger hits = new AtomicInteger();
    private AiClient client;

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/optimize", exchange -> {
            hits.incrementAndGet();
            exchange.getRequestBody().readAllBytes();
            Integer next = statuses.poll();
            int status = next == null ? otherwise : next;
            byte[] body = (status == 200 ? "{\"status\":\"OK\",\"solver\":\"POLICY\"}" : "{\"title\":\"error\"}")
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        server.start();
        AiProperties props = new AiProperties("http://127.0.0.1:" + server.getAddress().getPort(), null, 1000,
                Duration.ofSeconds(1), 1, Duration.ofMillis(10), WINDOW, WAIT, null);
        client = new AiClient(RestClient.builder(), props);
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    @Test
    void a503IsRetriedOnce() {
        statuses.add(503);
        assertThat(client.optimize(Map.of())).containsEntry("status", "OK");
        assertThat(hits).hasValue(2);
    }

    @Test
    void otherServerErrorsAreNotRetried() {
        statuses.add(500);
        assertThatThrownBy(() -> client.optimize(Map.of())).isInstanceOf(AiUnavailableException.class);
        assertThat(hits).hasValue(1);
    }

    @Test
    void a4xxIsNotRetriedAndDoesNotOpenTheCircuit() {
        otherwise = 422;
        for (int i = 0; i < WINDOW * 2; i++) {
            assertThatThrownBy(() -> client.optimize(Map.of())).isInstanceOf(AiRejectedException.class);
        }
        assertThat(hits).hasValue(WINDOW * 2);
        assertThat(client.circuitState()).isEqualTo(CircuitBreaker.State.CLOSED);
    }

    @Test
    void theCircuitOpensAtHalfFailuresAndClosesAgainAfterTheWait() throws InterruptedException {
        // 2 errori su 4 chiamate = 50%: il circuito apre
        statuses.add(500);
        statuses.add(500);
        for (int i = 0; i < WINDOW; i++) {
            try {
                client.optimize(Map.of());
            } catch (AiUnavailableException ignored) {
                // gli errori attesi
            }
        }
        assertThat(client.circuitState()).isEqualTo(CircuitBreaker.State.OPEN);

        // aperto: si fallisce subito, senza chiamare il servizio
        int before = hits.get();
        assertThatThrownBy(() -> client.optimize(Map.of()))
                .isInstanceOf(AiUnavailableException.class).hasMessageContaining("circuit breaker open");
        assertThat(hits).hasValue(before);

        // dopo l'attesa una chiamata di prova riuscita lo richiude
        Thread.sleep(WAIT.toMillis() + 100);
        assertThat(client.optimize(Map.of())).containsEntry("status", "OK");
        assertThat(client.circuitState()).isEqualTo(CircuitBreaker.State.CLOSED);
    }

    @Test
    void timeoutsAreRecognisedInsideTheWrappingException() {
        assertThat(AiClient.isTimeout(new ResourceAccessException("I/O", new SocketTimeoutException("Read timed out"))))
                .isTrue();
        assertThat(AiClient.isTimeout(new ResourceAccessException("I/O", new java.net.ConnectException("refused"))))
                .isFalse();
    }
}
