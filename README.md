# IPO Tracker

Personal tool that checks Indian mainboard IPOs and says whether to apply, aiming for listing-day gains.
**Not financial advice.**

- **Dashboard:** https://honeyjani.github.io/ipo-tracker/
- **Telegram alerts:** a morning plan, then the verdict on each IPO's last day (around 3 pm IST).
- **Rule (backtested on 114 mainboard IPOs in 2026):**
  - 🟢 Apply: QIB ≥ 20x **and** total ≥ 10x.
  - 🔴 Skip: QIB < 2x **or** total < 2x.
  - 🟡 Everything else.

Runs on GitHub Actions on weekdays at 09:30, 12:30, 14:50, 15:10, 15:30 and 15:50 IST.

On a laptop: `python3 ipo.py` opens the same dashboard in your browser.
