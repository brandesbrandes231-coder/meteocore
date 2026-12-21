# Anemos Outlook — visual stock revision

This package replaces the hand-drawn header/weather/footer approximations with raster assets cropped from the supplied Anemos Visual Stocks:
- Header (logo marks and rain ornament)
- Footer (legend, wave and experimental disclaimer)
- Nine weather tiles (day/night and rain categories)

The renderer still keeps dynamic text and forecast values generated from CSV.
Cocomat Pro remains substituted with Nunito Sans ExtraBold until the licensed font file is supplied.

Copy `assets/guide/anemos_guide_assets.jpg` and `scripts/render_posters.py` into the repository, replacing the existing renderer. Then run the existing GitHub Actions workflow to regenerate posters.
