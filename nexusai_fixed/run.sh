#!/bin/bash
# ============================================================
# NexusAI Research Intelligence — Ubuntu Setup & Run Script
# Automatically installs Java, downloads Kafka, starts broker
# ============================================================
set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
NC='\033[0m'

KAFKA_VERSION="3.7.0"
SCALA_VERSION="2.13"
KAFKA_DIR="kafka_${SCALA_VERSION}-${KAFKA_VERSION}"
KAFKA_TGZ="${KAFKA_DIR}.tgz"
KAFKA_URL="https://downloads.apache.org/kafka/${KAFKA_VERSION}/${KAFKA_TGZ}"
KAFKA_LOGS_DIR="/tmp/nexusai-kafka-logs"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${BLUE}"
echo "  ⬡  NexusAI Research Intelligence"
echo "  ======================================"
echo -e "${NC}"

# ── 1. Python ────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
  echo -e "${YELLOW}Installing Python 3...${NC}"
  sudo apt-get update -qq && sudo apt-get install -y python3 python3-pip python3-venv
fi
echo -e "${GREEN}✓ Python $(python3 --version | cut -d' ' -f2)${NC}"

# ── 2. Java (required for Kafka) ─────────────────────────────
if ! command -v java &>/dev/null; then
  echo -e "${YELLOW}Installing Java 17 (required for Kafka)...${NC}"
  sudo apt-get update -qq && sudo apt-get install -y openjdk-17-jre-headless
fi
echo -e "${GREEN}✓ Java $(java -version 2>&1 | head -1 | cut -d'"' -f2)${NC}"

# ── 3. Download Kafka ─────────────────────────────────────────
if [ ! -d "$SCRIPT_DIR/$KAFKA_DIR" ]; then
  echo -e "${BLUE}Downloading Apache Kafka ${KAFKA_VERSION}...${NC}"
  cd "$SCRIPT_DIR"
  
  # Try primary mirror, fall back to archive
  wget -q --show-progress "$KAFKA_URL" -O "$KAFKA_TGZ" || \
  wget -q --show-progress "https://archive.apache.org/dist/kafka/${KAFKA_VERSION}/${KAFKA_TGZ}" -O "$KAFKA_TGZ"
  
  tar -xzf "$KAFKA_TGZ"
  rm "$KAFKA_TGZ"
  echo -e "${GREEN}✓ Kafka ${KAFKA_VERSION} downloaded${NC}"
else
  echo -e "${GREEN}✓ Kafka ${KAFKA_VERSION} already present${NC}"
fi

KAFKA_HOME="$SCRIPT_DIR/$KAFKA_DIR"

# ── 4. Stop any existing Kafka / ZooKeeper ────────────────────
echo -e "${BLUE}Stopping any existing Kafka/ZooKeeper...${NC}"
pkill -f "kafka.Kafka" 2>/dev/null || true
pkill -f "zookeeper" 2>/dev/null || true
sleep 2

# Clean logs for fresh start
rm -rf "$KAFKA_LOGS_DIR"
mkdir -p "$KAFKA_LOGS_DIR/zookeeper" "$KAFKA_LOGS_DIR/kafka"

# ── 5. Start ZooKeeper ────────────────────────────────────────
echo -e "${BLUE}Starting ZooKeeper...${NC}"
# Update ZooKeeper data dir in config
sed -i "s|dataDir=.*|dataDir=$KAFKA_LOGS_DIR/zookeeper|g" "$KAFKA_HOME/config/zookeeper.properties"

"$KAFKA_HOME/bin/zookeeper-server-start.sh" -daemon "$KAFKA_HOME/config/zookeeper.properties"
sleep 4
echo -e "${GREEN}✓ ZooKeeper started${NC}"

# ── 6. Start Kafka Broker ─────────────────────────────────────
echo -e "${BLUE}Starting Kafka broker...${NC}"
# Update Kafka log dirs in config
sed -i "s|log.dirs=.*|log.dirs=$KAFKA_LOGS_DIR/kafka|g" "$KAFKA_HOME/config/server.properties"

"$KAFKA_HOME/bin/kafka-server-start.sh" -daemon "$KAFKA_HOME/config/server.properties"
sleep 6

# Verify broker is up
if "$KAFKA_HOME/bin/kafka-topics.sh" --bootstrap-server localhost:9092 --list &>/dev/null; then
  echo -e "${GREEN}✓ Kafka broker running on localhost:9092${NC}"
else
  echo -e "${RED}✗ Kafka broker failed to start. Check Java installation.${NC}"
  exit 1
fi

# ── 7. Create topic ───────────────────────────────────────────
echo -e "${BLUE}Creating Kafka topic 'research_papers'...${NC}"
"$KAFKA_HOME/bin/kafka-topics.sh" --bootstrap-server localhost:9092 \
  --create --if-not-exists \
  --topic research_papers \
  --partitions 3 \
  --replication-factor 1 2>/dev/null && \
  echo -e "${GREEN}✓ Topic 'research_papers' ready (3 partitions)${NC}" || \
  echo -e "${YELLOW}⚠ Topic may already exist — continuing${NC}"

# ── 8. Python virtualenv ──────────────────────────────────────
cd "$SCRIPT_DIR"
if [ ! -d "venv" ]; then
  echo -e "${BLUE}Creating Python virtual environment...${NC}"
  python3 -m venv venv
fi
source venv/bin/activate

echo -e "${BLUE}Installing Python dependencies...${NC}"
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo -e "${GREEN}✓ Python dependencies installed${NC}"

# ── 9. Data lake dirs ─────────────────────────────────────────
mkdir -p data_lake/raw data_lake/processed data_lake/chroma_db

# ── 10. Anthropic key ─────────────────────────────────────────
echo -e "${CYAN}"
echo "  ── Free LLM Providers (set ONE) ───────────────────"
if [ -n "$GROQ_API_KEY" ]; then
  echo "  ✅ Groq API key found   → using llama-3.1-70b (fast)"
elif [ -n "$GEMINI_API_KEY" ]; then
  echo "  ✅ Gemini API key found → using gemini-1.5-flash"
else
  # Check if Ollama is running
  if curl -s "$OLLAMA_HOST/api/tags" &>/dev/null; then
    echo "  ✅ Ollama detected      → using local LLM"
  else
    echo "  ⚠️  No LLM key set — using local rule-based analysis (no API needed)"
    echo ""
    echo "  To enable a free LLM, set ONE of:"
    echo "    export GROQ_API_KEY=gsk_...     # free at console.groq.com"
    echo "    export GEMINI_API_KEY=AIza...   # free at aistudio.google.com"
    echo "    (or install Ollama: curl -fsSL https://ollama.com/install.sh | sh)"
  fi
fi
echo "  ────────────────────────────────────────────────────"
echo -e "${NC}"

# ── 11. Launch FastAPI ────────────────────────────────────────
echo -e "${GREEN}"
echo "  ════════════════════════════════════"
echo "  🚀 NexusAI is starting!"
echo "  → App:   http://localhost:8000"
echo "  → Kafka: localhost:9092"
echo "  → Topic: research_papers (3 partitions)"
echo "  ════════════════════════════════════"
echo -e "${NC}"

# Trap to clean up Kafka on exit
cleanup() {
  echo -e "\n${YELLOW}Shutting down Kafka & ZooKeeper...${NC}"
  pkill -f "kafka.Kafka" 2>/dev/null || true
  sleep 2
  pkill -f "zookeeper" 2>/dev/null || true
  echo -e "${GREEN}✓ Shutdown complete${NC}"
}
trap cleanup EXIT INT TERM

cd "$SCRIPT_DIR/backend"
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
