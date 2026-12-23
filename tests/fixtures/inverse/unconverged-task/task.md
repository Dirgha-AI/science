# inverse-unconverged

The same forward model and the same observations as `inverse-recovery`, fitted
with a deliberately starved budget (learning rate 1e-3, five iterations): the
gradient criterion cannot be met, so the fit is `converged: false` and the run
must record `unconverged-sweep` instead of a score.
