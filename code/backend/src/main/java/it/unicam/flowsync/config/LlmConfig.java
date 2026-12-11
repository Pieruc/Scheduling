package it.unicam.flowsync.config;

import it.unicam.flowsync.planning.llm.LlmProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

/** Proprietà dell'LLM locale che legge il testo della richiesta (flowsync.llm.*). */
@Configuration
@EnableConfigurationProperties(LlmProperties.class)
public class LlmConfig {
}
