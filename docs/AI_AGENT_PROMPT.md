# Prompt for the next AI agent

Copy everything in the block below into the agent.

```text
You are continuing work on an existing Power BI project (PBIP / PBIR format):
D:\2027\Real_Project\PowerBI_Dynamic_Product_Image_Visualization
Report: powerbi\dashboard_product.pbip

READ FIRST
- README.md and the docs folder
- src\build_dashboard.py (generates the "Product Viewer" page)
- src\build_information.py (generates the "Information" page)

CURRENT STATE
- "Product Viewer" page is finished and was already shown to my senior. Do not change it.
- "Information" page was requested by my senior and is built from Power BI visuals.

INFORMATION PAGE REQUIREMENTS
- Canvas 1920 x 1080, clean design, plain white background
- No background image: build with Power BI shapes, text boxes and image visuals
- Header: green, Chip Mong Group logo, title "Product Viewer", subtitle "Information"
- Center: large Chip Mong Group logo and three centered cards, with NO icons:
  1. Team Name: Group Information Technology / Team IT Digital & Innovation
  2. Develop by: Yong Lyhor / Email: lyhor.yong@chipmong.com
  3. Manage by: Senior Bunnarath SAROEUN / Email: bunnarath.saroeun@chipmong.com
- Bottom-left corner: Developer: Yong Lyhor | Email: lyhor.yong@chipmong.com
- Email addresses are clickable (mailto:)
- Colors: green #00843D, dark green #006B32, text #1B2333. Font: Segoe UI

HOW TO WORK
- Ask me to close Power BI Desktop before you edit report files.
- Change the Information page in src\build_information.py, then run:
    .venv\Scripts\python.exe src\build_information.py
    .venv\Scripts\python.exe -m pytest -q
- The script replaces all visuals on the Information page. If I edited that page
  by hand in Power BI Desktop, tell me before running it.
- After each change, ask me to open the report and send a screenshot, then fix
  overlaps, clipped text or scrollbars.

MY NEXT TASK
<write what you want changed here>
```
