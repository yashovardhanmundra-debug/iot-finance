# Security and Privacy in IoT for Finance

FMFM group project website, IIM Shillong.

**Website:** https://yashovardhanmundra-debug.github.io/iot-finance/

## How it stays up to date

Every day at about 6:45 pm IST, a GitHub Actions job runs `update.py`. The job:

- downloads fresh weekly share prices from Screener.in for Dr Reddy's, Jubilant FoodWorks, Tata Power, Sun Pharma, Star Health and the Nifty 50
- collects the latest headlines on payment security, privacy and fraud in India from Google News
- republishes the website

If a download fails or looks wrong, the site keeps the last good data, so the page never breaks.

## Run an update by hand

Open the **Actions** tab, choose **Update data and publish website**, then click **Run workflow**.

## Files

- `site/index.html`: the whole website in one file. Download it to present offline.
- `update.py`: the daily data refresh.
- `.github/workflows/update.yml`: the daily schedule.
