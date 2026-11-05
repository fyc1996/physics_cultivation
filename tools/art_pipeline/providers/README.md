# AI Provider Adapter Contract

v1 does not select or call a paid/hosted provider. Keep the pipeline provider-neutral. A future adapter should expose concept generation, 3D generation and asynchronous job lookup, and record provider/model IDs, parameters, prompt, output paths, timestamps and available license metadata.

Before selecting a provider, confirm commercial-use rights, export formats, texture support, rate limits, asynchronous job behavior, data retention/deletion and API stability. Credentials must come from environment variables or a local secret manager; never commit them or write them into manifests/logs. Preserve raw output and provenance. The game runtime must never call authoring providers.
