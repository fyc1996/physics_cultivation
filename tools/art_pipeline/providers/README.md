# AI Provider Adapter Contract

No paid or hosted provider is selected in v1. The pipeline must remain provider-neutral.

A future provider adapter should expose these operations without changing the registry or Blender processor:

1. generate_concept(request) -> ConceptArtifact
2. generate_3d(concept, request) -> ModelArtifact
3. get_job(job_id) -> ProviderJobStatus for asynchronous services

Each result must include provider/model identifiers, request parameters, source prompt, output file paths, timestamps, and any provider-side license/usage metadata available. The adapter must download outputs into the asset's art/generated/ workspace, validate file existence and size, and record provenance in the asset manifest.

## Requirements before implementing a provider

- Confirm the provider supports the intended commercial use and the project's distribution regions.
- Confirm export formats and whether textures are included.
- Confirm rate limits, asynchronous job behavior, file retention and deletion policy.
- Keep credentials in environment variables or a local secret store; never place keys in prompts, JSON config committed to Git, logs, or asset manifests.
- Make retries idempotent and avoid charging twice for a repeated task where the provider supports idempotency keys.
- Preserve the raw provider output and its provenance.

The game runtime must never call these authoring providers. Generated assets are imported into the offline game build as ordinary local resources.
