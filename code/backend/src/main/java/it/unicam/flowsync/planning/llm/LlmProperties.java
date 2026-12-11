package it.unicam.flowsync.planning.llm;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

/**
 * LLM locale che legge il testo della richiesta (A.4), per esempio Gemma servito da LM Studio o Ollama con l'API
 * compatibile OpenAI ({@code POST {baseUrl}/chat/completions}). Spento di default: senza {@code enabled} la richiesta
 * la leggono solo le regole di {@code InterpretService}, come nella demo.
 */
@ConfigurationProperties(prefix = "flowsync.llm")
public record LlmProperties(Boolean enabled, String baseUrl, String model, Duration timeout, Integer maxTokens) {

    public LlmProperties {
        enabled = enabled != null && enabled;
        baseUrl = baseUrl == null || baseUrl.isBlank() ? "http://localhost:1234/v1" : baseUrl.replaceAll("/+$", "");
        model = model == null || model.isBlank() ? "google/gemma-3-4b" : model;
        timeout = timeout == null ? Duration.ofSeconds(180) : timeout;
        maxTokens = maxTokens == null ? 2000 : maxTokens;
    }
}
