FROM agent0ai/agent-zero:latest

LABEL maintainer="Cortex Project"
LABEL description="Agent Zero with Cortex tools and dependencies"

# Install Python dependencies needed by Cortex tools
RUN /opt/venv-a0/bin/pip install --no-cache-dir \
    qdrant-client \
    psycopg2-binary \
    redis \
    sentence-transformers

# Copy Cortex tools into the image
COPY agent-zero-data/usr/projects/cortex/src/cortex_tools/ /a0/usr/projects/cortex/src/cortex_tools/
COPY agent-zero-data/usr/settings.json /a0/usr/settings.json
COPY agent-zero-data/usr/secrets.env /a0/usr/secrets.env
COPY agent-zero-data/usr/.env /a0/usr/.env
COPY agent-zero-data/usr/chats/ /a0/usr/chats/
COPY agent-zero-data/usr/memory/ /a0/usr/memory/
COPY agent-zero-data/usr/plugins/ /a0/usr/plugins/
COPY agent-zero-data/usr/skills/ /a0/usr/skills/
COPY agent-zero-data/usr/workdir/ /a0/usr/workdir/
COPY agent-zero-data/usr/scheduler/ /a0/usr/scheduler/
COPY agent-zero-data/usr/uploads/ /a0/usr/uploads/
COPY agent-zero-data/usr/knowledge/ /a0/usr/knowledge/
COPY agent-zero-data/usr/api/ /a0/usr/api/
COPY agent-zero-data/usr/agents/ /a0/usr/agents/

# Set proper ownership
RUN chown -R root:root /a0/usr/
