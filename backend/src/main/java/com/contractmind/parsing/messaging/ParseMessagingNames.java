package com.contractmind.parsing.messaging;

public final class ParseMessagingNames {
    public static final String MAIN_EXCHANGE = "contract.parse.exchange";
    public static final String MAIN_QUEUE = "contract.parse.queue";
    public static final String MAIN_ROUTING_KEY = "contract.parse.execute";
    public static final String RETRY_EXCHANGE = "contract.parse.retry.exchange";
    public static final String RETRY_QUEUE = "contract.parse.retry.queue";
    public static final String RETRY_ROUTING_KEY = "contract.parse.retry";
    public static final String DEAD_EXCHANGE = "contract.parse.dlx";
    public static final String DEAD_QUEUE = "contract.parse.dead.queue";
    public static final String DEAD_ROUTING_KEY = "contract.parse.dead";

    private ParseMessagingNames() {}
}
