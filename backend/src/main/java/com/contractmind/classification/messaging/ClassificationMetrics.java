package com.contractmind.classification.messaging;

import com.contractmind.classification.model.ClassificationDecision;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class ClassificationMetrics {
    private final Counter success;
    private final Counter failure;
    private final Counter retry;
    private final Counter dead;
    private final Timer duration;
    private final DistributionSummary confidence;

    public ClassificationMetrics(MeterRegistry registry) {
        success = registry.counter("contractmind.classification.success");
        failure = registry.counter("contractmind.classification.failure");
        retry = registry.counter("contractmind.classification.retry");
        dead = registry.counter("contractmind.classification.dead");
        duration = registry.timer("contractmind.classification.duration");
        confidence = DistributionSummary.builder("contractmind.classification.confidence")
                .baseUnit("ratio").minimumExpectedValue(0.01).maximumExpectedValue(1.0)
                .register(registry);
    }

    public Timer.Sample start() { return Timer.start(); }
    public void success(Timer.Sample sample, ClassificationDecision decision) {
        success.increment();
        confidence.record(decision.confidence().doubleValue());
        sample.stop(duration);
    }
    public void retry(Timer.Sample sample) { retry.increment(); failure.increment(); sample.stop(duration); }
    public void dead(Timer.Sample sample) { dead.increment(); failure.increment(); sample.stop(duration); }
    public void invalid() { dead.increment(); failure.increment(); }
}
