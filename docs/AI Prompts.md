Using OpenCode with Docker SBX.

Steps:

* Check the PDF file with instructions, export them to a Markdown file. Protect the document structure.
* Check the exported instructions, summarize what is needed.
  * Export the summary into a Markdown file.
* Draw up an implementation plan. Keep it short and to the point. No need for detailed explanation on each item, focus on the bigger picture. Export to "Plan.md".
* Can we use streamlit or a similar Python framework to handle frontend needs without creating a new Javascript based project? Analyze the pros and cons, list the options as plans/01.1
  * Create two very simple projects / webpages to demonstrate how what we need would be implemented in streamlit and nicegui.
    * Make sure the demo projects are using uv and latest related Python tooling properly. Pin the demo dependencies to their current latest.
    * Any chance to have more modern-looking demos? These are functional, but they look so plain. We don't need fancy interactions, but we need at least a basic concept of a dashboard.

* Keep the main project setup from 01-project-setup.md but we will need to improve/update Python tooling details and enrich the docker compose setup. Use https://github.com/ulgens/python-anything/ for backend project setup, use https://github.com/ulgens/django-blasphemy/ for docker setup. Update "01-project-setup.md" accordingly, do not implement yet.
* Start implementing the basic project setup for the backend FastAPI component. Use the details from "01-project-setup". No working endpoint except health check is needed, but I need to be able to run and validate Docker and CI setups.
  * Update the 01-project-setup and implementation to use Python==3.15.*
  * Check https://github.com/ulgens/django-blasphemy/blob/main/docker-compose.yml and make use of the same code volume mount setup.
  * Make sure Dockerfile uses "fastapi run" with hot reload enabled and add a note about it's not prod ready.
  * Remove ./data and ./docs entries from compose, they already accessible under /code

* Revisit 04-backend-apis. Add /servers APIs. These APIs should use Redis as datastore, add Redis setup to the project with docker compose. Make sure Redis data is disk backed and not lost when restarted. Each endpoint should have tests enough to validate their functionality is intact, but keep them simple.
  * The project should check data/servers.json during startup, and create servers from that data if they are missing.

* Revisit 02-domain-model-and-configuration. Implement if anything is still missing.

* Revisit step 03 docs. Revisit the instructions.md. Make sure there is no independent - irrelevant choices in the plan and everything follows the instructions.
* Complete the implementation for #3

* Check 04 and validate it perfectly fits with the instructions.md file. Then, implement missing endpoints.

* Revisit 05-dashboard.md and instructions.md, ensure that the plan perfectly fits the instructions. We will create the frontend using react. Make a small research about modern React UI libraries and find 3 alternatives with easy implementation / usage but relatively good looking results. Create an analysis/comparison as 05.1
* Implement the dashboard following existing planning #5. Follow the mantine recommendations from plan #5.1. Make use "Mantine UI" if you think it can help to achieve cleaner code and more elegant look. Implement both dark and light modes.
  * Make sure package.json and Dockerfile has the latest and pinned dependencies.
  * No need for nginx in frontend Dockerfile. Make sure the setup is optimized for development and supports hot code reload.
  * Ensure that frontend's docker setup follows the practices from backend's, in terms of volumes, code mount, startup command, how the package - lock file is mounted etc.

* Follow the expectations in the instructions.md and build a root level README.md. Find a copy left - public domain sepia / monotone image drawing of a jungler and use it as hero image in the root readme.

* Add a new workflow for frontend tests and implement the tests necessary to cover basic frontend functionality.

* Revisit plan #6, ensure it's up to date, then proceed with it.

* Create a plan for bonus step "Simulation visualization UI"
  * Continue with the implementation.
  * When I'm browsing the timeline, there is no way to see the current system resources - usage of given server.
    * Ensure the ticks on the timeline sider visually aligns with the timeline visualization.
* Add a history page and list past runs. If needed, store an additional copy of the run on the disk with a timestamped so data will persist.
  * Run history should include timeline visualization too.
    * Server resource view in history details is missing
  * Make sure history page and each history record has its own unique url
    * Use UUID7 as run ID instead of the current timestamp approach

* Create a plan for bonus step "Multiple, interchangeable scheduling strategies"
  * Check https://www.geeksforgeeks.org/system-design/load-balancing-algorithms/ and plan the strategy options around these known approaches.
* Does the current implementation comply with "A server may execute multiple requests concurrently, as long as..." part of instructions? If not, document why but also fix it.
  * Make sure the timeline view reflects server's resource / capacity details.
  * On timeline, hovering on a element doesn't work anymore - it activates the playhead drag function. Playhead movement should be interacted via the ticks axis and requests should show their tooltips as before.
  * Timeline has single line for each server, make sure it reflects the latest multiple concurrent requests allowed approach.
    * "CPU" under server resource view should show the total busy resource, not "cpu units each"
    * "Rate limit" should show the total number of requests on the related resource and the related tick, not how many started.
* Add servers with random but sensible resources, validate that the current fcfs approach is executed properly and visualization options works without any issue. Inspect / document what happens in case of a tie between servers.
  * It seems the current default fcfs approach doesn't respect the concurrency limit, fix it.
