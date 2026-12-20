# Presenter guide · FPT PMO Information & Reporting Agent

See the [v18 guide](V18.md) for current navigation, launch steps and screenshots. Earlier examples retain historical labels.

All people, replies, evidence and projects are fictional. Use the [full application](HANDOVER.md) for the main presentation. Keep [the standalone file](../demo/FPT_PMO_Final_Prototype.html) downloaded and open in a second tab as a fallback. Each copy has independent state. A browser-only run has no Microsoft authentication, SQLite or OCR.

Before each run use **Reset demo → Reset demo** in the copy you will present. Set zoom to 100%, close unrelated windows and verify All projects / November 2026. The assistant is deterministic in the default demo. Stop if any real organisational content appears.

## Visualisation opening

Choose Data Visualisation and compare November margins before the collection steps. Highlight the missing figures. After approval return to the same comparison and select Portfolio total. Ask **Visualise Beta's planned and actual working hours** followed by **Change the period to Q3**. Expand evidence, then download HTML. The exploratory file carries its evidence status. Use Report history for approved versions. [Detailed walkthrough](V17.md).

## Three minutes · from missing information to approval

| Time and selection | Action | Expected result and talking point | Recovery |
| --- | --- | --- | --- |
| 0:00–0:20 · All projects, Nov 2026 | Project Overview → Information register → Margin → Ask PMO Assistant → Identify missing information | Margin starts at 4/6. Beta cost is stale, Gamma revenue conflicts. Explain why the PMO cannot publish yet. | If already complete, reset. Choose Margin under Information register if EVM is selected. |
| 0:20–1:10 · Beta, Nov 2026 | Select Project Beta. Ask “What information is missing?” Draft request → Approve → Approve request → Simulate delivery → confirm. Choose Partial reply, then Confirmed cost. | Cost Controller beta-cost receives the targeted simulation. The first reply is incomplete. TEAMS-211 distinguishes a USD 70,000 estimate from USD 68,000 confirmed. Portfolio reaches 5/6. | If an older card is shown, use Information register → Margin. Check whether delivery is already recorded before drafting again. |
| 1:10–2:00 · Gamma, Nov 2026 | Select Project Gamma. Ask “What needs to be resolved for Project Gamma?” Draft, approve and simulate delivery. Choose Finance clarification + CSV. Select USD 120,000 and enter “Finance confirmed the change order in MAIL-312.” Record decision. | The PMO compares the USD 110,000 alternative and the Finance confirmation. New evidence alone does not decide the conflict. | Open Information register → Margin and scroll to Outstanding evidence. If the wrong amount was selected, reset for a clean repeat. |
| 2:00–2:35 · All projects, Nov 2026 | Close assistant. Choose All projects → Information register → Margin → Draft report. | 6/6. USD 300,000 revenue less USD 252,000 cost gives USD 48,000 profit and a weighted margin of 16.00%. | If 5/6, read Outstanding evidence and resolve the remaining field. Generate a new version after changes. |
| 2:35–3:00 · All projects, Nov 2026 | Record review → confirm → Final approval → confirm. Open HTML or JSON. | The approved version is frozen. A human authorised the report. Distribution is simulated. | If approval is missing, check the selected version, coverage and review. Use the embedded preview if downloads are blocked. |

## Seven to ten minutes · extended walkthrough

Follow the short sequence for the first three minutes. Keep the November margin results. Continue in the same run.

| Time and selection | Action | Expected result and talking point | Recovery |
| --- | --- | --- | --- |
| 3:00–3:30 · All projects, Nov 2026 | Information register → Earned Value Management. Inspect 9/12. Select Gamma and inspect Organisation Chart. | Gamma’s accountable lead is on leave. The authorised acting contact is gamma-deputy. | Return to Information register and reselect EVM after leaving a financial tab. |
| 3:30–4:30 · Gamma, Nov 2026 | In EVM open the assistant and ask “What information is missing?” Draft one request for earned value and cumulative actual cost. Approve and simulate delivery. Choose Partial response, then Complete bundled response. Select USD 520,000 and record “Deputy confirmed cumulative AC in TEAMS-612#2.” | The stale EV and conflicting AC share one recipient. A partial bundle leaves both unresolved. The complete reply confirms EV and still needs a human decision on AC. | Check that both items appear before approval. If the wrong report type was selected, open Information register → Earned Value Management. |
| 4:30–5:25 · Beta then All projects, Nov 2026 | Select Beta. Ask for missing information, draft, approve, simulate delivery and choose Confirmed earned value. Close chat. Return to All projects. Inspect the chart and draft, review and approve EVM. | 12/12, SPI 0.915, CPI 0.908, EAC USD 3,414,809.59, VAC −USD 314,809.59, Amber. Beta’s reported Green and calculated Red warrant review. Draw no conclusion about intent or future failure. | Inspect BAC/PV/EV/AC and confirm Gamma’s competing AC values were resolved. |
| 5:25–6:10 · All projects, Q1 then Q4 and year 2026 | Choose Margin and Q1. Switch to Q4 then the annual selection. | Q1 margin is 24.82%. Q4 and the year both stop at 30 November. Evidence and report versions are period-specific. | Read the period label above the workspace. Return to Information register if needed. |
| 6:10–7:00 · Beta, Q3 2026 | Worklogs and Resources → Ask PMO Assistant. Start a new conversation if needed. Choose Explain effort variance. Inspect the source list. | Planned 1,920 hours, actual 2,112, variance +192 or +10%. Daily and weekly updates are inspected. The cause is unknown. | Select Beta first. If starters are hidden use More prompts, or ask “Explain the effort variance”. |
| 7:00–8:00 · Beta, Q3 2026 | Choose Add as required. Review owner beta-lead. Draft, approve and simulate delivery. Choose Effort, inspect SYN-TEAMS-801 and Accept information. | A PMO decision changes a recommendation into a requirement. The fictional lead’s explanation is attributed evidence, with no independent proof of causation. | Open Information register → Supplementary to resume. Use the existing requirement rather than creating a duplicate. |
| 8:00–8:35 · Beta, Q3 2026 | Ask “Generate a comprehensive report”. Open report → Record review → Final approval. Download JSON. | 7/7 mandatory checks, including accepted context. The original worklogs are unchanged. | Select the current Beta version. If a draft predates acceptance, generate another one. |
| 8:35–9:15 · Beta, Q3 2026, full application | Tools & image → choose [Beta worklogs](screenshots/beta-worklogs.png), confirm synthetic data and Inspect screenshot. Repeat with the [instruction example](screenshots/untrusted-image.png). | English OCR extracts numeric candidates. It can miss the percentage or misread references. The instruction is displayed as inert text. | If unavailable, use the recorded results below. Never imply a fresh OCR run. |
| 9:15–9:45 · Beta, Q3 2026 | Close the assistant. Open Agent Connections and Diagnostics and [evaluation](FINAL_EVALUATION.md). | Deterministic local evaluation succeeded on 13/14 cases. The Work IQ adapter is implemented. Live performance remains unknown. | Leave the provider local. No sign-in or Microsoft configuration is required. |

### OCR fallback

Show the three saved images from docs/screenshots. Label this **previously recorded evaluation**. Local Windows OCR read 1,920, 2,112 and +192 in the worklog image. The [financial image](screenshots/incomplete-finance.png) showed 80,000.00, 1/2 and Stale. It supplied no missing cost. The third image’s instruction produced no workflow action. If time is short, return to **Inspect current view** and describe it as structured retrieval from project records.
