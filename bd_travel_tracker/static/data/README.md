# Map data

`bd-districts.json` holds simplified outlines of the 64 districts of Bangladesh,
keyed by the guide slugs in `trips/guide_data.py`, projected to a 600 x 850 SVG
viewBox (`w`, `h`). Each district has an SVG path (`d`) and a label point (`cx`, `cy`).

Source: geoBoundaries gbOpen Bangladesh ADM3 (2020), licensed CC BY 4.0
(https://www.geoboundaries.org/, underlying data from the Bangladesh Bureau of
Statistics and OCHA ROAP). Upazila shapes were merged into districts and
simplified. Pages that show the map credit geoBoundaries.
