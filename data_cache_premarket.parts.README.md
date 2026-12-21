# data_cache_premarket — split archive

The raw cache (1,045 JSON files, 139 MB, premarket gap events) is excluded from git
by `.gitignore` (`data_cache_*/`). It is stored here as a gzipped tarball (16 MB),
base64-encoded and split into 9 text parts of ≤2.5 MB
(`data_cache_premarket.tar.gz.b64.part-aa` … `part-ai`, 21.8 MB total) — the push
route accepts text only and rejects bodies over ~2 MB, so the binary tarball cannot
go up as-is.

Reassemble on the VPS:

```bash
cat data_cache_premarket.tar.gz.b64.part-* | base64 -d > data_cache_premarket.tar.gz
tar -xzf data_cache_premarket.tar.gz
```

Or rsync the raw directory from the VM instead (see `prompt-build-scanner-tren-vps.md`).
