# Live Market Scanner

Win Dashboard. Έχει τέσσερις καρτέλες:

**Pre-Session:** συμπέρασμα ημέρας, VIX, bias 8 παραγόντων, ημερολόγιο, δείκτες, ομόλογα και Fed, κέρδη των top 20, νέα και checklist. Τα στοιχεία βρίσκονται στο `desk_data.json` και ενημερώνονται αυτόματα κάθε εργάσιμη και Κυριακή.


**Live αγορές:** widgets του TradingView που ενημερώνονται ζωντανά. Ticker tape στην κορυφή και Market Overview για ΗΠΑ, Ευρώπη, Ασία, ομόλογα, δολάριο και εμπορεύματα.

**Γράφημα:** Advanced chart του TradingView με EMA και VWAP. Επιλέγεις σύμβολο και timeframe από 1 λεπτό έως εβδομάδα.

**Ζώνες & 200DMA:** ανανεώνεται κάθε 60 δευτερόλεπτα και δείχνει:
- VIX με τις ζώνες του συστήματος (<13, 13–17, 17–20, 20–25, >25) και intraday γράφημα
- Futures ES, NQ, YM, RTY
- Scanner δεικτών: S&P 500, Nasdaq 100, Dow, Russell, Euro Stoxx 50, DAX, FTSE, CAC, Nikkei, Hang Seng, Shanghai, KOSPI (1 μέρα, 5 μέρες, 1 μήνας, θέση σε σχέση με τον 200DMA)
- Δολάριο, πετρέλαιο, χρυσός, EUR/USD
- Αμερικανικά ομόλογα 3M–30Y (επίσημα στοιχεία U.S. Treasury μέσω FRED)

## Δοκιμή στον υπολογιστή σου

```bash
pip install -r requirements.txt
streamlit run app.py
```
Ανοίγει μόνο του στο http://localhost:8501

## Δημοσίευση με link για φίλους (δωρεάν)

1. Φτιάξε λογαριασμό στο https://github.com και ένα νέο **public** repository, π.χ. `live-scanner`.
2. Ανέβασε τα `app.py`, `tv_widgets.py` και `requirements.txt` (Add file → Upload files → Commit).
3. Μπες στο https://share.streamlit.io με τον λογαριασμό GitHub.
4. **Create app** → διάλεξε το repository, branch `main`, αρχείο `app.py` → **Deploy**.
5. Σε 1–2 λεπτά παίρνεις link τύπου `https://<όνομα>.streamlit.app` και το στέλνεις σε όποιον θέλεις. Δεν χρειάζονται λογαριασμό για να το δουν.

Όταν αλλάζεις κάτι στο GitHub, το app ενημερώνεται μόνο του. Αν δεν το ανοίξει κανείς για μερικές μέρες, «κοιμάται» και ξυπνάει με ένα κλικ.

## Σημειώσεις

- **Live τιμές:** τα widgets φορτώνουν απευθείας από το TradingView. Ορισμένοι δείκτες εμφανίζονται με καθυστέρηση, όπως ορίζει το TradingView για τα δωρεάν δεδομένα. Τα CME futures (ES/NQ) δεν δίνονται στα δωρεάν widgets, οπότε χρησιμοποιούνται τα αντίστοιχα CFD των δεικτών (π.χ. FOREXCOM:SPXUSD).
- **Τιμές στην καρτέλα «Ζώνες & 200DMA»:** έρχονται από Yahoo Finance (yfinance), μια ανεπίσημη πηγή με καθυστέρηση έως ~15 λεπτά. Για εκτέλεση trades χρησιμοποίησε την πλατφόρμα σου.
- **Αποδόσεις ομολόγων:** επίσημα στοιχεία, αλλά ημερήσια (ενημερώνονται μία φορά τη μέρα).
- **Αν σταματήσει να φέρνει τιμές:** συνήθως φταίει αλλαγή στο Yahoo. Τρέξε `pip install -U yfinance` και, στο Streamlit Cloud, Reboot app.
- Ανάλυση και εκπαίδευση, όχι επενδυτική συμβουλή.
