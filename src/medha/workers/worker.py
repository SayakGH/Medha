from rq import SimpleWorker
from medha.database.redis_client import get_redis_client


def main():
    worker = SimpleWorker(
        ["document_ingestion"],
        connection=get_redis_client(),
    )

    worker.work(with_scheduler=True)


if __name__ == "__main__":
    main()