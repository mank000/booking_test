from taskiq.middlewares import SmartRetryMiddleware

retry_middleware = SmartRetryMiddleware(
    default_retry_count=5,
    default_delay=2,
    use_jitter=True,
    use_delay_exponent=True,
    max_delay_exponent=60,
)
