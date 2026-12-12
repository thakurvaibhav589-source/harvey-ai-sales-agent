# Meridian Demo Script (7–9 minutes)

Use the existing saved Nexora Technologies workspace for the main flow. The QA Contact / Example Domain records are test fixtures only; do not present them as real customers or verified leads. For the multi-company segment, use a disposable database copy or create a clearly labeled temporary company and remove it only from that disposable copy.

## 1. Introduction (30 seconds)

“Meridian is a local-first sales intelligence workspace. It connects product context to prospect research and outreach while keeping AI generation on the local machine.”

## 2. Architecture and privacy boundary (45 seconds)

Show **Local AI & Logs**. Point out the configured local Ollama model, local embedding readiness, task history, and that fresh public research requires network access. Explain that text generation has no cloud fallback.

## 3. Dashboard overview (30 seconds)

Show the product, prospect, and evidence counts and the workflow checklist. Explain that counts reflect saved workspace data, not fabricated market analytics.

## 4. Business profile (45 seconds)

Open **Business** and review Nexora's saved details. Show the generated profile, generation time, and freshness indicator. Do not edit the persistent record during the demo.

## 5. Company and product isolation (45 seconds)

Switch between existing companies if available. In a demo database, create a second labeled fixture and show its separate form and products. Show that returning to Nexora restores its saved context. Avoid changing or deleting production data.

## 6. Product and ICP (45 seconds)

Open **Products & ICPs**, select Nexora's saved product, and review its product-specific ICP. If demonstrating generation, explain that it can take tens of seconds on laptop hardware.

## 7. Prospect creation and research (75 seconds)

Open **Prospects**. Show a labeled QA prospect and its product association. In a disposable copy, demonstrate manual entry or CSV import. In **Research & Signals**, show the source URL, title, excerpt, collection time, and unverified label. Explain that a missing website must be added before fresh collection.

## 8. Signals, problems, and scoring (60 seconds)

Open **Outreach** and run buying-signal and problem analysis only when the selected prospect has saved evidence. If evidence supports neither, show the honest empty state. Run scoring and explain its deterministic factor breakdown, including missing versus negative evidence.

## 9. Personalized email (45 seconds)

Generate a draft and review its subject, message, evidence, and missing information. Emphasize that this is a draft and the app does not send it.

## 10. Reply classification (30 seconds)

Paste a clearly labeled sample reply and show the local classification, explanation, and model confidence estimate.

## 11. Offline capabilities and close (30 seconds)

Explain that local inference and saved-data analysis can work offline after model setup. Cite the dated firewall-isolated workflow matrix in OFFLINE_ACCEPTANCE_RESULTS.md only if that execution passes; live website research and OSM discovery require a network. Close by summarizing the business → product/ICP → prospect/evidence → analysis → draft workflow.
