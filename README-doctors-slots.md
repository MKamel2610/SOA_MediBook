# JSP Doctors & Slots (student 6, Phase 1)

## Run
1. Set `team.number` in `src/main/resources/config.properties`.
2. Start MySQL and the Doctor & Schedule Service (port 5002).
3. Open this folder as a Maven project (JDK 17+), build `medibook.war`, deploy it on Tomcat 10.x.
4. Log in, then open http://localhost:8080/medibook/doctors

## My files
- `servlet/DoctorServlet.java`, `servlet/SlotServlet.java`
- `index.jsp`, `slots.jsp`

## Shared files (agree with student 5)
- `client/ApiClient.java`, `ApiException.java`: HTTP calls and errors (GET only; login/register need a POST method)
- `config/AppConfig.java`, `config.properties`: URLs and team number
- `util/Web.java`: login check, error forward, HTML escaping
- `error.jsp`, `css/style.css`, `pom.xml`, `web.xml`

## Agreement with student 5
- After login: `session.setAttribute("patient_id", id)`, then redirect to `/doctors`.
- `login.jsp` sits in the web root.

## How it works (for the discussion)
1. The browser calls a servlet. The servlet redirects to `login.jsp` if there is no `patient_id` in the session.
2. `DoctorServlet` calls `GET /api/doctors` to fill the dropdown, and again with `?specialty=` when filtering.
3. `SlotServlet` validates `doctor_id`, calls `GET /api/doctors/{id}` and `GET /api/doctors/{id}/slots`,
   then groups the slots by date in a `TreeMap`.
4. The servlet puts the data in request attributes and forwards to the JSP. JSPs never call Flask.
5. Errors: a 4xx/5xx reply shows the service's `error.message` on `error.jsp`.
   Connection refused or a 3 second timeout shows "This service is temporarily unavailable, please try again".
6. Text from services is escaped before printing, to prevent script injection.
