# inverse-recovery

Fit a two-term decaying-exponential model `y(t) = a_1 exp(-t/tau_1) + a_2 exp(-t/tau_2)`
to 21 synthetic observations of a known truth (`a = [2.0, 0.8]`, `tau = [1.2, 6.0]`)
by gradient descent from `a = [1.0, 1.0]`, `tau = [4.0, 1.0]`.

The fit must meet `max|dL/dz| <= 1e-9` and recover both amplitudes and both decay
constants to 1%, or it is refused as an unconverged sweep. The sealed evaluator
scores the fitted parameters by negative RMSE against the same observations.
