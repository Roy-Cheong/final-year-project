# Data folder

Nothing in this folder is committed except this file (see `.gitignore`).

Place the dataset here so the layout is:

```
data/
  baseline/
    cm.json
    pm.ndjson.gz
    fm.json
    entity_labels.json
    sources.json
    run_config.json
  pm_parquet/          <- created by scripts/convert_pm_to_parquet.py
```

Then run once:

```
python scripts/convert_pm_to_parquet.py
```
