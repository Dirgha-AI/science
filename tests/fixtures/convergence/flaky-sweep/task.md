# flaky-sweep

A seeded sweep that spends a persisted iteration budget: the first invocation
converges (residual 2.4e-07 after 34 iterations, score 0.91), later invocations
hit the cap (residual 0.31 after 4000 iterations) and must be refused. Models a
stochastic optimiser that converged once and not on the run that is recorded.
