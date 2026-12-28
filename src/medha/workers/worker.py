from rq import Worker 
from medha.database.redis_client import get_redis_client 
 
 
def main(): 
    Worker(["document_ingestion"], connection=get_redis_client()).work( 
        with_scheduler=True 
    ) 
 
 
if __name__ == "__main__": 
    main()