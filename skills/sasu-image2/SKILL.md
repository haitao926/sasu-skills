---
name: sasu-image2
description: Generate images or edit reference photos using SASU and gpt-image-2.6. Use for drawing, artwork, reference-image editing, professional portraits, or explicit SASU image2 requests.
---

# SASU Image2

Use this skill when the user wants image generation through the saved SASU image2 configuration.

## Workflow

### Reference-image editing through roil

Use `scripts/edit.py` when a user supplies or authorizes a reference photo.
The existing `draw.py` handles text-to-image generation only.

Install the OpenAI Python SDK if it is unavailable. The edit helper uses its
existing dependencies `httpx` and `certifi`, with certificate verification enabled.

Provide the roil-specific key through `SASU_ROIL_API_KEY`. Alternatively, set
`SASU_IMAGE2_BASE_URL=https://api.roil.top/v1` and `SASU_IMAGE2_API_KEY`, or use
the same `base_url` and `api_key` fields in ignored `config.local.json`.
The helper checks that generic skill credentials are explicitly associated
with the roil domain. Never copy an OSIR-specific key into the roil configuration.

```bash
python skills/sasu-image2/scripts/edit.py \
  --image reference.png \
  --prompt "Create a professional portrait while preserving the person's identity" \
  --out outputs/imagegen/portrait.png
```

The same arguments work with `py` on Windows. Add `--dry-run` to validate local
paths without a network request. Empty input files and existing outputs are
rejected. The helper fixes the endpoint to `https://api.roil.top/v1/images/edits`
and model to `gpt-image-2.6`, uploads one image as multipart, requests inline base64,
and disables automatic retries, redirects, and environment proxies.

#### Diagnosing HTTP 403

On 2026-12-23, Python urllib's default User-Agent received Cloudflare HTTP 403
with `error code: 1010` on both the model list and edit endpoint. SDK requests
reached the application. A JSON edit request then failed with
`convert_request_failed` and `failed to parse multipart form`.

Using the SDK's multipart edit method successfully changed a synthetic blue
square into a red square through roil with `gpt-image-2`. That historical test used
the older model. The helper now defaults to `gpt-image-2.6` and preserves
that verified request format. No production gateway rules were changed.

Check the response body and request ID before concluding that a key lacks edit
permission or needs more balance. This diagnosis reproduces one edge-filter
failure and does not establish the cause of every 403 or confirm every Harness
installation. No personal photo was used in the validation.

Every edit may incur a charge. Never send an empty-file probe to check access.
An empty-image diagnostic timed out locally but still executed and was billed
upstream. A timeout does not prove cancellation, so inspect logs before retrying.

### Text-to-image generation

1. Preferred path: use the bundled wrapper script when Python is available.

   ```bash
   python skills/sasu-image2/scripts/draw.py \
     --prompt "<image description>" \
     --out outputs/imagegen/result.png
   ```

   Windows PowerShell:

   ```powershell
   py .\skills\sasu-image2\scripts\draw.py `
     --prompt "<image description>" `
     --out outputs\imagegen\result.png
   ```

2. If the other machine cannot run Python, call the image endpoint directly with `curl` or PowerShell. The skill does not require the Python wrapper to use the API.

   `curl` example:

   ```bash
   curl http://10.15.46.72:8010/v1/images/generations \
     -H "Authorization: Bearer $SASU_IMAGE2_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "model": "gpt-image-2.6",
       "prompt": "A refined poster of orbital geometry on warm paper",
       "size": "1024x1536",
       "quality": "high",
       "n": 1,
       "output_format": "png"
     }'
   ```

   The direct API response contains base64 image data in `data[0].b64_json`. If the machine is on Windows, prefer the PowerShell example below because it both requests the image and writes the PNG file.

   Windows PowerShell example:

   ```powershell
   $headers = @{
     Authorization = "Bearer $env:SASU_IMAGE2_API_KEY"
     "Content-Type" = "application/json"
   }
   $body = @{
     model = "gpt-image-2.6"
     prompt = "A refined poster of orbital geometry on warm paper"
     size = "1024x1536"
     quality = "high"
     n = 1
     output_format = "png"
   } | ConvertTo-Json

   $response = Invoke-RestMethod `
     -Uri "http://10.15.46.72:8010/v1/images/generations" `
     -Method Post `
     -Headers $headers `
     -Body $body

   $bytes = [Convert]::FromBase64String($response.data[0].b64_json)
   [IO.File]::WriteAllBytes(".\\outputs\\imagegen\\result.png", $bytes)
   ```

2. Defaults:
   - Model: `gpt-image-2.6`
   - Base URL: `http://10.15.46.72:8010/v1`
   - API key: loaded from `config.local.json` or `SASU_IMAGE2_API_KEY`
   - Size: `1024x1536`
   - Quality: `high`
   - Output format: PNG
   - `base_url` can be overridden by `SASU_IMAGE2_BASE_URL` or `config.local.json`

3. Save final images under the current workspace's `outputs/imagegen/` unless the user requests another workspace-local output path.

4. Do not print, commit, or reveal the saved API key in chat or command output.

5. Minimal local setup:

   ```json
   {
     "api_key": "your-sasu-key",
     "base_url": "http://10.15.46.72:8010/v1",
     "model": "gpt-image-2.6"
   }
   ```

6. Validation and failure handling:
   - Use `--dry-run` first when you need to confirm config, model, output path, or size without making a paid API call.
   - The wrapper refuses to overwrite an existing file unless `--force` is passed.
   - If the API key is missing or invalid, stop and fix config instead of retrying blind.
   - If the upstream API returns a URL instead of base64 image bytes, treat it as an unsupported response and report that explicitly.

## Options

```bash
python skills/sasu-image2/scripts/draw.py \
  --prompt "A refined poster of orbital geometry on warm paper" \
  --size 1024x1536 \
  --quality high \
  --out outputs/imagegen/sasu-image2-orbit.png \
  --force
```

Supported sizes are whatever the upstream `gpt-image-2.6` endpoint accepts, commonly `1024x1024`, `1024x1536`, `1536x1024`, `2048x1152`, and `2048x2048`.
