.PHONY: data dataset experiments cycles figures models dashboard test all

data:        ; python scripts/download_data.py
dataset:     ; python scripts/build_dataset.py
experiments: ; python scripts/run_experiments.py
cycles:      ; python scripts/run_cycles.py
figures:     ; python scripts/make_figures.py
models:      ; python scripts/train_final.py
dashboard:   ; python scripts/update_dashboard.py
test:        ; pytest -q
all: data dataset experiments cycles figures models
