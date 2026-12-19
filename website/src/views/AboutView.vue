<template>
  <p class="eyebrow">Bale / methodology</p><h1>Know what the numbers mean.</h1>
  <div class="panel section-gap">
    <h2>Recorded sales, seven days ahead</h2>
    <p>Forecasts estimate completed-sale item/package units at area/category, store/category and store/product-variant scopes. Sales suppressed by stockouts or missing reporting do not measure all latent customer demand. Unknown training observations remain gaps. Historical reports retain accepted recorded subtotals with coverage warnings.</p>
    <h2>Validation chooses; the final test reports</h2>
    <p>CPU LightGBM, XGBoost, Random Forest and two weekday baselines are evaluated chronologically on shared eligible keys. Version 2 publishes the best trained candidate by validation MAE and warns when a baseline has lower error. Preprocessing fits inside each training fold; final test never selects a replacement. A0 uses historical/calendar features; A1 adds seasons, A2 adds store-origin geography, and A3 uses historical aggregate behavior only when supplied. Adding a feature does not demonstrate improvement or causality.</p>
    <h2>Keep source, forecast and interpretation separate</h2>
    <p>Research area trends describe participating stores by store-origin geography. Store Geographic Sales separately describes verified buyer delivery destinations, not inferred residence. Unknown areas stay unknown. The map uses public indicative Panabo polygons and PSGC joins with attribution. These are not citywide population estimates or geographic future forecasts.</p>
    <p>Configured events overlap; historical sales and seasonal comparisons are descriptive, not causal uplift. Growth requires comparable complete periods. Changing the historical event/year never extends the seven-day forecast. Product/category estimates remain independent. No calibrated confidence intervals are supplied.</p>
    <h2>A local static simulation</h2>
    <p>Results are synthetic-only, checksum-verified files. No Python models run in this website, and raw input inspection never trains models. Rule-based synthetic customer rankings are not personal numeric forecasts. Availability stays unknown without evidence; no stock warnings are invented.</p>
    <p>Role switching is not authentication. Files are held in memory, with no persistence or external upload. Refresh clears imported runs. Training and changed configurations require another Colab run and export. There is no FastAPI service or production Bale integration.</p>
  </div>
</template>
