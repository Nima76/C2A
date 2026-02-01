## 1. Platform Goal

this platform build under PRIDE project to automatically transforms abstract security controls from compliance standards into executable adversary emulation profiles for [CALDERA](https://github.com/mitre/caldera). The platform bridges the gap between high-level security requirements and practical red team operations in Industrial Control Systems (ICS) environments.

**Key Capabilities:**
- AI-Assisted parsing of security standards and extracting security controls
- Automatically maps extracted security controls to MITRE ATT&CK for ICS techniques using semantic similarity and LLM-based reasoning
- Generates platform-specific CALDERA abilities with executable commands with verification of experts as suppervisor Human-in-the-loop
- Produces ready-to-use adversary profiles for CALDERA operations
- Provides a web UI for job management, ability customization, and adversary profile generation

## 2. Inputs: Security Standards
Users submit jobs via the web UI with:
- **Standard file and name**: The compliance document containing security controls
- **Target platform**: Operating system (Windows, Linux, Darwin) of the adversarial agent
- **Context**: Additional environment details of the use case
- **Notes** (optional): Use-case specific information

## 3. Outputs: CALDERA Adversary Profile
generates complete, ready-to-use CALDERA adversary profiles that can directly imported into Caldera. 
In addition, it allowes experts to use AI in order to generate test commands based on the provided context of use case.

### Output Artifacts
1. **CALDERA Adversary**: Created/updated directly via CALDERA API
2. **Job Document**:
   - Extracted Security controls/Threat model
   - Mapped techniques for each Threat
   - Execution order of Abilities
   - Agent deployment instructions: Platform-specific commands to deploy CALDERA agents (Sandcat)

## 4. Data Flow & Architecture

Platform follows a microservices architecture with event-driven communication:

![System Architecture](./assets/systemarchitecture.png)

### Service Components

#### 1. Platform API
- REST endpoints for job creation, management, and status
- File upload handling (standards, context)


#### 2. Parser Service
- **Input**: Job ID, standards and use-case context
- **Processing**:
  1. Extract text from PDF/JSON/YAML/TXT
  2. Summarize use-case context using LLM
  3. Extract security requirements from standard
  4. Select relevant threads based on requirements
- **Output**: Normalized security controls

#### 3. Mapper Service
- **Input**: Job ID, security controls / thread models
- **Processing**:
  1. Map controls or threads to MITRE ATT&CK Mitigations using STIX data and LLM-based relevance scoring
  3. Extract all techniques within a same mitigation which can be used as countermeasure againsts each thread
- **Output**: security controls/threat mapped to Mitre ATT&CK Techniques

#### 4. Profile synthesizer 
- **Input**: Job ID, mapped techniques
- **Processing**:
  1. Query CALDERA for available abilities per technique
  2. Filter by target platform compatibility
  3. Generate missing abilities using AI or manual experts input
  4. Create/update adversary profile in CALDERA
- **Output**: CALDERA adversary profile

### State Management
All job state is centralized in MongoDB with the following schema:
- `job_id`: UUID
- `status`: Workflow state (e.g., "parsed", "mapped", "ready")
- `payload`: Controls, techniques, abilities, orders
- `agent`: Deployment commands, platform, group
- `adversary`: CALDERA adversary ID and ability list

## 6. How to Run the System

### 6.1 System Requirements

#### Hardware
- **CPU**: Multi-core processor (4+ cores recommended)
- **RAM**: 8 GB minimum, 16 GB recommended
- **Disk**: 10 GB free space

#### Software
- **Docker**: 20.10+ with Docker Compose v2
- **Operating System**: macOS, Linux, or Windows with WSL2

#### External Dependencies
- **CALDERA Server**: Running instance with API access
  - Version: 4.0+
  - API key configured (RED or ADMIN access)
  - Accessible from Docker host
- **LLM Server**:
  - Ollama or compatible OpenAI-style API
  - Model: Any
  - Accessible from Docker host

### 6.2 System Startup
#### Step 0: Clone and Run CALDERA
Concise installation steps ([src](https://github.com/mitre/caldera/blob/master/README.md)):
```Bash
git clone https://github.com/mitre/caldera.git --recursive
cd caldera
pip3 install -r requirements.txt
python3 server.py --insecure --build
```

#### Step 1: Clone Platform Repository
```bash
git clone <repository-url>
cd PRIDE
```

#### Step 2: Configure Environment
Create/edit `.env` file with your settings:
```bash
# LLM Configuration
LLM_BASE_URL="http://host.docker.internal:11434"
LLM_MODEL="gpt-oss:120b-cloud"

# CALDERA Configuration
CALDERA_SERVER_URL="http://host.docker.internal:8888"
CALDERA_API_KEY="your_caldera_api_key_here"
CALDERA_API_KEY_RED="ADMIN123"

```

**Important**: in case of using Ollama as free LLM model provider you can keep the current settings, but Model can be replaced with either local or cloud models

#### Step 3: Start Services
##### 3.2: Run Service
```bash
docker compose up --build -d
```

This starts:
- **Kafka + Zookeeper**: Message broker
- **MongoDB**
- **API** (port 8080): Backend REST API
- **Parser, Mapper, Connector**: Processing services
- **UI** (port 3000): Web interface

#### Step 4: Verify Startup
```bash
docker compose ps
```
All services should show `running` or `Up` status.

Check logs:
```bash
docker compose logs -f 
```

#### Step 5: Access Web UI
Open browser: `http://localhost:3000`

### 6.3 End-to-End Test

#### Test Scenario: IEC 62443 to CALDERA Profile

**Step 1: Create Job**
1. Navigate to `http://localhost:3000`
2. Click "+ Create new job"
3. Fill in job details:
   - **Name**: "Test IEC 62443"
   - **Standard Name**: "IEC 62443-3-3"
   - **Target OS**: Linux
   - **Note**: "Test run for network segmentation controls"
4. Upload standard file (PDF/JSON/TXT)
5. Upload context file
6. Click "Create Job"

**Step 2: Monitor Processing**
The job progresses through these states:
1. `Waiting for agent deployment` → Initial state
2. `parsing` → Parser extracts controls
3. `parsed` → Security Controls extracted
4. `mapping` → Mapper identifies techniques
5. `mapped` → Techniques mapped
6. `building_metadata` → Profile synthesizer queries CALDERA
7. `ready` → Adversary profile ready

**Step 3: Review Abilities**
1. Click on the job in the list
2. Inspect extracted security contols/threats, Mapped thecniques and reasoning in ```Controls & Mapping``` section
2. Inspect abilities in ```Overview``` section
4. Edit/customize commands if needed
5. Reorder abilities using drag-and-drop

**Step 4: Verify in CALDERA**
1. Open CALDERA UI: `http://localhost:8888` (or your CALDERA_SERVER_URL)
2. Navigate to "Adversaries"
3. Find adversary named `pride_adv_<job_name>`
4. Verify abilities are listed in correct order

**Step 5: Deploy Agent**

1. Run testbed ([refer to section 5 for more details](#5-validation-ertms-ics-testbed)):
```
cd ertms-testbed/
docker compose up --build -d
```
2. attach to labhost container to execute the plan
```
docker exec -it labhost bash
```

3. Use CALDERA for agent deployment command
2. Deploy Agent on `labhost` (test container)
3. Verify agent appears in CALDERA agents list

**Step 6: Run Operation in CALDERA**
1. Create new operation in CALDERA
2. Select the generated adversary
3. Choose deployed agent
4. Start operation
5. Monitor execution

#### Expected Results
- ✅ Job completes without errors
- ✅ Controls/Threats extracted match standard content
- ✅ Techniques mapped to MITRE ATT&CK for ICS
- ✅ Adversary created in CALDERA with correct abilities
- ✅ Agent deploys successfully
- ✅ Operation executes abilities in order

#### Troubleshooting

**Parser fails**:
- Check PDF is text-readable (not scanned image)
- Verify LLM server is accessible
- Check parser logs: `docker compose logs parser`

**Mapper returns no techniques**:
- Ensure controls are extracted successfully
- Verify LLM timeout is sufficient (default 300s)
- Check mapper logs: `docker compose logs mapper`

**Profile Synthesizer fails to create adversary**:
- Verify CALDERA_API_KEY is correct
- Check CALDERA server is accessible from Docker
- Ensure CALDERA user has write permissions
- Check connector logs: `docker compose logs connector`

**Agent won't deploy**:
- Verify target platform matches job configuration
- Ensure network connectivity from target to CALDERA
- Check CALDERA documentations

#### Cleanup
```bash
docker compose down
docker compose down -v  # Also remove volumes (MongoDB data)
```

## 5. Validation: ERTMS ICS Testbed

### 5.1 Testbed Overview

We established a representative "On-Board Train Control" network inspired by **ERTMS** (European Rail Traffic Management System) principles, specifically simulating the internal interaction. This testbed provides an ICS environment for validating adversary emulation techniques.

**Purpose:**
- Validate generated CALDERA abilities against real ICS protocols (Modbus TCP)
- Test security control effectiveness in a controlled environment
- Demonstrate attack scenarios on critical infrastructure systems
- Provide isolated network for safe adversary emulation

### 5.2 Testbed Architecture

![System Architecture](./assets/testbed.png)

The testbed consists of four containerized components communicating over an isolated network (`icsnet` - 172.28.0.0/24):

#### Component Details

**1. HMI (Human-Machine Interface)**
- **IP:** 172.28.0.10
- **Role:** Operator console for speed control
- **Protocol:** Modbus TCP client
- **Functionality:**
  - Interactive CLI for entering speed commands
  - Sends commands to EVC on port 15020
  - Writes to holding register HR0
- **File:** `ertms-testbed/hmi.py`

**2. EVC (European Vital Computer)**
- **IP:** 172.28.0.20
- **Ports:** 15020 (Modbus server), mapped to host 15020
- **Role:** Safety-critical validation layer
- **Protocol:** Modbus TCP server and client
- **Functionality:**
  - Receives speed commands from HMI
  - Validates against threshold (default 80 km/h)
  - Rejects commands exceeding threshold
  - Forwards valid commands to PLC
- **Security Control:** Speed limit enforcement (THRESHOLD configurable)
- **File:** `ertms-testbed/evc.py`

**3. PLC (Programmable Logic Controller)**
- **IP:** 172.28.0.30
- **Ports:** 502 (Modbus), mapped to host 1502
- **Role:** Field controller / actuator interface
- **Protocol:** Modbus TCP server with proxy
- **Functionality:**
  - Exposes Modbus TCP on standard port 502
  - Internal server on 127.0.0.1:1502
  - Stores speed value in HR0
  - Logs all write operations
- **Security Control:** IP-based access control
  - `PLC_ALLOW_ANY_CLIENT=0/1`
    - 1->Restrict connections
    - 0->Allow connections
  - `PLC_ALLOWED_CLIENT_IP=172.28.0.20`: 
    - allowed client to send command when connections are restricted
- **File:** `ertms-testbed/plc.py`

**4. LABHOST (Attack Platform)**
- **IP:** 172.28.0.40
- **Role:** Security testing and CALDERA agent host
- **OS:** Ubuntu with network tools
- **Functionality:**
  - Execute adversary emulation operations
  - Network reconnaissance and attacks
- **File:** `ertms-testbed/Dockerfile.lab`

### 5.3 Security Controls Implemented

1. **Validate inputs to PLC**
   - Enforces input speed in limited range
   - Rejects commands exceeding threshold
   - Prevents unsafe operations
   - **Tests:** Input validation

2. **PLC IP-Based Access Control**
   - Restricts Modbus connections to authorized clients
   - Default: Only EVC (172.28.0.20) allowed
   - Implements network segmentation
   - **Tests:** Network segmentation, authentication bypass

3. **Protocol-Level Security**
   - Modbus TCP (unauthenticated by design)
   - Exposes typical ICS protocol vulnerabilities
   - **Tests:** Protocol manipulation, unauthorized access

### 5.4 Attack Scenarios

The testbed enables validation of these MITRE ATT&CK for ICS techniques:

| Technique ID | Name | Attack Vector |
|--------------|------|---------------|
| T0885 | Commonly Used Port | Scan for Modbus on ports 502/15020 |
| T0801 | Monitor Process State | Read HR0 to observe speed values |
| T0836 | Modify Parameter | Write to HR0 to change speed |
| T0855 | Unauthorized Command Message | Send Modbus commands directly to PLC |
| T0883 | Internet Accessible Device | Exploit exposed port 1502 |

### 5.5 Running the Testbed

#### Quick Start
```bash
cd ertms-testbed/
docker compose up --build -d
```

#### Verify Components
```bash
docker compose ps
# Expected: plc, evc, hmi, labhost all running

docker compose logs -f
```

#### Interactive HMI Test
```bash
docker attach hmi
# Enter speed values (e.g., 50, 70, 90)
# Observe: values ≤80 accepted, >80 rejected
# Detach: Ctrl+P, Ctrl+Q
```

#### Deploy CALDERA Agent on LABHOST
```bash
# Access labhost
docker exec -it labhost bash

# Deploy Caldera Agent
```

#### Monitor PLC Activity
```bash
docker compose logs -f plc
# Observe: Accepted connections, register writes, rejected attempts
```

#### Test Security Controls

**Test 1: Normal Operation (Valid)**
```bash
# From HMI
docker attach hmi
Speed> 50   # Should succeed (< threshold)
```

**Test 2: Threshold Violation (Blocked by EVC)**
```bash
# From HMI
Speed> 100  # Should be rejected by EVC
```

**Test 3: Bypass EVC (Direct PLC Access)**
```bash
# From labhost or external tool
python3 -c "
from pymodbus.client import ModbusTcpClient
c = ModbusTcpClient('172.28.0.30', port=502)
c.connect()
c.write_register(0, 100)  # Bypasses EVC validation
c.close()
"
# If PLC_ALLOW_ANY_CLIENT=0: Connection rejected
# If PLC_ALLOW_ANY_CLIENT=1: Succeeds (security violation!)
```

### 5.6 Testbed Configuration

Edit `ertms-testbed/docker-compose.yml` to adjust security controls:

```yaml
plc:
  environment:
    PLC_ALLOW_ANY_CLIENT: "0"       # "1" to disable IP filtering
    PLC_ALLOWED_CLIENT_IP: "172.28.0.20"

evc:
  environment:
    SPEED_THRESHOLD: "80"           # Adjust max speed limit
    PLC_HOST: "172.28.0.30"
    PLC_PORT: "502"
```

### 5.7 Cleanup
```bash
cd ertms-testbed/
docker compose down
docker compose down -v  # Remove volumes
```

### 5.8 Integration with Platform

1. **Context File:** Use `ertms-testbed/Context.txt` when creating jobs in PRIDE
2. **Standard:** Upload IEC 62443 as standard file (`ertms-testbed/FR3-SR5.3 input validation.txt`)
3. **Target Platform:** Select "Linux" (matches labhost)
4. **Adversary Deployment:** Use labhost as agent deployment target
5. **Validation:** Execute generated adversary profile against testbed
6. **Observe:** Monitor PLC logs, EVC validation, and network traffic



## Architecture Notes

### Technology Stack
- **Backend**: Python 3.11+, Flask, Kafka (kafka-python), PyMongo
- **Frontend**: React 18, TypeScript, Vite, TanStack Query
- **Infrastructure**: Docker, Kafka, MongoDB, Nginx
- **AI/ML**: LLM integration (Ollama/OpenAI-compatible APIs)
- **Security**: CALDERA API integration

### Scalability
- Services are stateless and horizontally scalable
- Kafka ensures reliable message delivery
- MongoDB provides persistent job state
- LLM calls are timeout-protected (300s default)


## References
- [MITRE ATT&CK for ICS](https://attack.mitre.org/matrices/ics/)
- [CALDERA Documentation](https://caldera.readthedocs.io/)
- [IEC 62443 Standards](https://www.isa.org/standards-and-publications/isa-standards/isa-iec-62443-series-of-standards)
- [PRIDE]()