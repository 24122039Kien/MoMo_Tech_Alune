# Scam Guard: choosing how the LLM verdict raises the risk

Random sample of 150 messages of the training split (seed 42, exact duplicates
removed); 149 answered; 37 labelled scam or spam.
Chain `gemini:gemini-3.5-flash-lite -> template`.

| Policy | Precision | Recall | False positive rate |
|---|---|---|---|
| high: is_scam and risk=high | 0.872 | 0.919 | 0.0446 |
| high: is_scam, risk=high, not spam_ads | 0.886 | 0.838 | 0.0357 |
| medium+: is_scam (any) | 0.661 | 1.000 | 0.1696 |
| medium+: is_scam, not spam_ads | 0.717 | 0.892 | 0.1161 |
| medium+: is_scam, not (spam_ads below high) | 0.720 | 0.973 | 0.125 |
