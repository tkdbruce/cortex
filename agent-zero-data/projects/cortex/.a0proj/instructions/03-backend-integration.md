# Backend Integration
- Services are accessed via their Docker hostnames on the `cortex_net` network.
- Use environment variables from `.a0proj/variables.env` for connection strings.
- Database: PostgreSQL at `postgresql://{user}:{password}@{host}:{port}/cortex`
