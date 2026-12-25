# Development Guide

This is the primary developer entry point for contributors and AI coding agents.

## Python validation

Run the complete Python test suite from the integration root:

```sh
python -m unittest discover -s tests -p 'test_*.py'
```

## ESPHome validation requires temporary secrets

> **AI/test instruction:** Before running any ESPHome `config` or `compile` command, create `esphome/secrets.yaml` with test-only values. The file is intentionally ignored by Git and must not be committed.

The checked-in examples `esphome/signalduino_rx_433.yaml` and `esphome/signalduino_rx_868.yaml` include the shared `esphome/signalduino_rx.yaml` configuration, which resolves these secret keys:

```yaml
wifi_ssid: "test-wifi"
wifi_password: "test-password"
api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="
```

These values are only configuration-validation placeholders. Replace them with real credentials only in a local, untracked `secrets.yaml`; never commit credentials or the generated file.

From the integration root, validate both gateway examples with:

```sh
esphome config esphome/signalduino_rx_433.yaml
esphome config esphome/signalduino_rx_868.yaml
```

To perform a full firmware build, run:

```sh
esphome compile esphome/signalduino_rx_433.yaml
esphome compile esphome/signalduino_rx_868.yaml
```

After validation or compilation, remove the temporary file if it was created by the test environment:

```sh
rm esphome/secrets.yaml
```

## Current source-of-truth plan

Read `docs/REFACTORING_PLAN.md` before multi-step implementation work. Continue phases in order, keep every phase runnable, update its status only after implementation and tests, and record any documented blocker separately.
