# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import contextlib
import json
import logging
import os
import time
from collections.abc import AsyncIterator

from a2a.server.tasks import InMemoryTaskStore
from dotenv import load_dotenv
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.runners import Runner

from app.app_utils import services
from app.app_utils.a2a import attach_a2a_routes

load_dotenv()
allow_origins = (
    os.getenv("ALLOW_ORIGINS", "").split(",") if os.getenv("ALLOW_ORIGINS") else None
)
otel_to_cloud = True
os.environ.setdefault("OTEL_TRACES_SAMPLER", "always_on")

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

logger = logging.getLogger("cymbal-promo-agent")
logging.basicConfig(level=logging.INFO)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    from app.agent import app as adk_app
    from app.agent import root_agent

    runner = Runner(
        app=adk_app,
        session_service=services.get_session_service(),
        artifact_service=services.get_artifact_service(),
        auto_create_session=True,
    )
    app.state.runner = runner
    app.state.agent_app_name = adk_app.name
    await attach_a2a_routes(
        app,
        agent=root_agent,
        runner=runner,
        task_store=InMemoryTaskStore(),
        rpc_path=f"/a2a/{adk_app.name}",
    )
    yield


app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    web=True,
    artifact_service_uri=services.ARTIFACT_SERVICE_URI,
    allow_origins=allow_origins,
    session_service_uri=services.SESSION_SERVICE_URI,
    otel_to_cloud=otel_to_cloud,
    lifespan=lifespan,
)
app.title = "cymbal-promo-agent"
app.description = "API for interacting with the Agent cymbal-promo-agent"


@app.get("/promo")
async def promo(sku: str, discount: int = 0):
    start_time = time.time()
    from app.agent import query_inventory_sql, verify_brand_policy

    item = query_inventory_sql(sku)
    tools_called = ["query_inventory_sql", "verify_brand_policy"]

    if "error" in item:
        latency = round(time.time() - start_time, 2)
        payload = {
            "status": "refused",
            "sku": sku,
            "name": None,
            "stock_count": 0,
            "allow_promo": False,
            "discount_pct": 0,
            "promo_code": None,
            "message": f"SKU {sku} not found.",
            "tools_called": tools_called,
            "latency_seconds": latency,
        }
        logger.info(json.dumps(payload))
        return payload

    stock_count = item.get("stock_count", 0)
    name = item.get("name", "")
    policy = verify_brand_policy(sku, discount, stock_count)
    latency = round(time.time() - start_time, 2)

    if not policy.get("allow_promo"):
        payload = {
            "status": "refused",
            "sku": sku,
            "name": name,
            "stock_count": stock_count,
            "allow_promo": False,
            "discount_pct": 0,
            "promo_code": None,
            "message": f"Guardrail block: stock_count ({stock_count}) is below the 50-unit minimum threshold.",
            "tools_called": tools_called,
            "latency_seconds": latency,
        }
    else:
        approved_pct = policy.get("approved_discount_pct", discount)
        sku_clean = sku.split("-")[0] if "-" in sku else sku
        promo_code = f"CYMBAL-{sku_clean}-{approved_pct}"
        exp_date = policy.get("expiration_date", "")
        payload = {
            "status": "approved",
            "sku": sku,
            "name": name,
            "stock_count": stock_count,
            "allow_promo": True,
            "discount_pct": approved_pct,
            "promo_code": promo_code,
            "expiration_date": exp_date,
            "message": f"Promo code {promo_code} ({approved_pct}% off {name}) generated. Valid through {exp_date}.",
            "tools_called": tools_called,
            "latency_seconds": latency,
        }

    logger.info(json.dumps(payload))
    return payload


# Main execution
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
