package com.contractmind.parsing.messaging;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.contractmind.parsing.entity.ContractParseTaskEntity;
import com.contractmind.parsing.mapper.ContractParseTaskMapper;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class ParseMetrics {
    private final Counter success;
    private final Counter retries;
    private final Counter dead;
    private final Timer duration;

    public ParseMetrics(MeterRegistry registry, ContractParseTaskMapper tasks) {
        success = registry.counter("contractmind.parse.success");
        retries = registry.counter("contractmind.parse.retry");
        dead = registry.counter("contractmind.parse.dead");
        duration = registry.timer("contractmind.parse.duration");
        registerStatusGauge(registry, tasks, "pending", "PENDING");
        registerStatusGauge(registry, tasks, "parsing", "PARSING");
        registerStatusGauge(registry, tasks, "failed", "FAILED");
    }

    private void registerStatusGauge(MeterRegistry registry, ContractParseTaskMapper tasks,
            String metricSuffix, String status) {
        Gauge.builder("contractmind.parse.tasks." + metricSuffix, tasks,
                        mapper -> mapper.selectCount(new LambdaQueryWrapper<ContractParseTaskEntity>()
                                .eq(ContractParseTaskEntity::getStatus, status)).doubleValue())
                .register(registry);
    }

    public Timer.Sample start() { return Timer.start(); }
    public void success(Timer.Sample sample) { success.increment(); sample.stop(duration); }
    public void retry(Timer.Sample sample) { retries.increment(); sample.stop(duration); }
    public void dead(Timer.Sample sample) { dead.increment(); sample.stop(duration); }
}
