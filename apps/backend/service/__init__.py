from util.redis import (
    RedisService,
    AsyncRedisService,
    NewRedisService,
)


class Services:

    @staticmethod
    def redis():
        return RedisService()

    @staticmethod
    def new_redis(db: int = None):
        return NewRedisService(db=db)

    @staticmethod
    def a_redis():
        return AsyncRedisService()
