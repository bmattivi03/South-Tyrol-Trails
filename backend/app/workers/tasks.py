import asyncio
from arq import create_pool
from arq.connections import RedisSettings

async def health_check(ctx):
    return "ok"

class WorkerSettings:
    functions = [health_check]
    redis_settings = RedisSettings(host="redis")

if __name__ == "__main__":
    from arq.worker import run_worker
    run_worker(WorkerSettings)
