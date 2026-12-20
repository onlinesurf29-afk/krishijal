Mandi Price Reference – KrishiJal

1. Purpose

This document describes the cached crop-price reference values used by the KrishiJal domain portfolio.

The current dataset contains eight crop entries associated with the Latur APMC market. These values are reference baselines and must not be interpreted as verified live Latur APMC modal prices.

2. Current Data Source and Status

File: data/domain/mandi_prices_cache.json

Market reference: Latur APMC
Season reference: Kharif Marketing Season 2026–27
Unit: INR per quintal

Price status: MSP-anchored reference baselines (live Latur APMC Agmarknet modal verification pending).

The cached modal-price fields currently match their respective benchmark values. Therefore, they do not independently establish actual market transactions or observed APMC modal rates.

3. Crop-wise Cached Reference Values

Crop

Cached price (₹/quintal)

Benchmark field (₹/quintal)

Bajra

2900

2900

Jowar

4023

4023

Moong

8780

8780

Urad

8200

8200

Tur

8450

8450

Soybean

5708

5708

Cotton

8267

8267

Sugarcane

340

340

These are the values currently stored in the project cache. They should be reviewed against official season-specific benchmarks and verified market observations before being used as current market quotations.

4. MSP, FRP and APMC Modal Price

These terms represent different types of price information:

MSP (Minimum Support Price): Government-announced minimum support benchmark for applicable crops.

FRP (Fair and Remunerative Price): Government-announced benchmark applicable to sugarcane.

APMC modal price: The most frequently reported price for a commodity in a specified agricultural market and reporting period.

MSP and FRP are not interchangeable with actual APMC modal prices.

5. Sugarcane FRP Note

Sugarcane is governed by Fair and Remunerative Price (FRP), rather than the ordinary MSP system.

The Government of India announced a 2026–27 sugarcane FRP of ₹365 per quintal at a basic sugar recovery rate of 10.25%.

The current cache contains ₹340 under the field msp_2026_27_inr_qtl. This value should not be represented as the verified 2026–27 sugarcane FRP.

The existing cached modal value must not be replaced with the FRP, because FRP is a benchmark and not an observed Latur APMC modal price.

6. Verification Requirements

Before these cached values are presented as current Latur APMC market prices, the following information should be verified:

Commodity and variety.

Market name and location.

Reporting date.

Minimum, maximum and modal prices.

Price unit and data source.

Official Agmarknet market observations should be preferred for live-market verification.

7. Official References

Government of India, Press Information Bureau – Kharif Marketing Season 2026–27 MSP announcement, 13 May 2026.

Government of India, Press Information Bureau – Sugarcane FRP for 2026–27, 5 May 2026.

Department of Agriculture and Farmers Welfare – MSP statement for Kharif Marketing Season 2026–27.

8. Project Limitation

The current implementation uses an offline JSON cache through src/tier4_portfolio/mandi_client.py.

The returned source identifier apmc_offline_cache indicates that cached data is being used. It does not establish that the cached prices have been verified against current Latur APMC market arrivals.

Live Agmarknet verification remains pending.
