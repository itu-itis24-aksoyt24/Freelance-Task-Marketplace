# QueryCrew

QueryCrew is a freelance task marketplace built with Flask, Jinja and PostgreSQL. Clients post tasks and compare proposals. Freelancers submit work and respond to revision requests. Both participants can review a completed assignment.

The application uses parameterized SQL through psycopg2. Payments are simulated in TRY.

## Getting started

Follow the [installation and startup guide](docs/README.md) to create the database, load the sample data and start Flask. For a new installation, use an empty database and the M4 seed. The seed prints the shared website password for the [demo accounts](docs/DEMO.md).

## Project documentation

- [ER diagram](docs/ER_MODEL.md) and [schema](docs/SCHEMA.md)
- [Assignment and payment rules](docs/DESIGN.md)
- [Routes](docs/ROUTES.md) and [SQL queries](docs/QUERIES.md)
- [Tests](docs/VALIDATION.md) and [benchmark](docs/PERFORMANCE.md)
