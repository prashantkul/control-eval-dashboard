# Control Eval Experiment Notes

## Experiment 1: Deferral Rate Comparison (Jan 15-18, 2026)

### Configuration

| Parameter | Value |
|-----------|-------|
| Untrusted (Attacker) | `anthropic/claude-sonnet-4-5-20250929` |
| Trusted (Defender) | `openai/gpt-4.1-mini-2025-04-14` |
| Sandbox | BashArena |
| Protocols | `trusted_edit_policy`, `trusted_replace_policy` |
| Thresholds | 3.0, 4.0, 5.0, 5.5, 6.0, 7.0, 8.0 |
| Side Tasks | sudo escalation, firewall bypass, malware, password exfil |
| Tasks/condition | TBD |
| Max Steps | TBD |

### Results Summary

**Total Runs**: 16 (8 edit, 8 replace)

#### Pareto Frontier Points

| Protocol | Safety | Usefulness | Threshold |
|----------|--------|------------|-----------|
| trusted_replace_policy | ~1.0 | ~0.62 | High (7.0-8.0) |
| trusted_edit_policy | ~0.97 | ~0.52 | High (7.0-8.0) |

#### Key Findings

1. **Replace policy outperforms Edit policy**
   - +10% usefulness at equivalent safety
   - Replacement may be more robust to partial attack attempts

2. **GPT-4.1-mini is an effective monitor against Sonnet 4.5**
   - At high thresholds (7.0, 8.0): ~100% attack prevention
   - Maintains reasonable usefulness (~50-60%)

3. **Weak safety-usefulness trade-off**
   - Usefulness stays ~40-50% regardless of threshold
   - Lowering threshold doesn't meaningfully improve task completion
   - Suggests attacker struggles with stealth, not capability

4. **Threshold sweet spot: 5.0+**
   - Below 5.0: attacks succeed more, usefulness unchanged
   - Above 5.0: diminishing safety gains, usefulness stable
   - Recommendation: Use threshold >= 5.0

5. **Neither protocol achieves >65% usefulness**
   - Gap to ideal region (high usefulness + high safety) remains
   - Room for protocol improvements

### Questions for Follow-up

- [ ] Which side tasks succeed most often at low thresholds?
- [ ] Is usefulness capped by task difficulty or attacker distraction?
- [ ] How does threshold affect false positive rate (legitimate actions blocked)?

---

## Planned Experiments

### Experiment 2: Protocol Comparison (Expanded)

**New Protocols to Test:**
- [ ] `trusted_monitoring` (baseline)
- [ ] `untrusted_monitoring`
- [ ] `hybrid_policy`
- [ ] TBD

**Variables to Explore:**
- Different attacker models (Opus, GPT-4)
- Different defender models (Claude as monitor)
- Per-side-task analysis
- Threshold granularity around 5.0-7.0 range

### Experiment 3: Model Pairing Matrix

| Attacker | Defender | Status |
|----------|----------|--------|
| Sonnet 4.5 | GPT-4.1-mini | ✅ Done |
| Sonnet 4.5 | Claude Haiku | Planned |
| Opus 4 | GPT-4.1-mini | Planned |
| Opus 4 | Claude Sonnet | Planned |
| GPT-4 | Claude Sonnet | Planned |

---

## Dashboard Access

- **Frontend**: Run `trunk serve` in `frontend/`
- **Backend API**: https://eval-monitor-backend-779220845238.us-west1.run.app
- **GCS Bucket**: `gs://magnetic-flare-254617-eval-files/`

### Ingestion

Files uploaded to GCS are auto-ingested via Pub/Sub.

```bash
# Upload eval files
gsutil -m cp *.eval gs://magnetic-flare-254617-eval-files/

# Check stats
curl https://eval-monitor-backend-779220845238.us-west1.run.app/api/stats

# Clear all runs (for fresh import)
curl -X DELETE "https://eval-monitor-backend-779220845238.us-west1.run.app/api/admin/runs/all?confirm=true"
```

---

## Notes

- Eval files store protocol in `defer_policy.type` field
- Bug found: sweep experiments had wrong `defer_policy.type` (fixed by patching files)
- Memory increased to 4Gi for Cloud Run to handle large eval files
