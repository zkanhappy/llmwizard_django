import pymongo

MONGO_URI = "mongodb://Evolve:Evolve7643*@9.169.249.136:27017/?authSource=admin"
DB_NAME = "evolve"

client = pymongo.MongoClient(MONGO_URI)
db = client[DB_NAME]

collections = [
    "ChatHistory",
    "ImageChatHistory",
    "VideoHistory"
]

for coll_name in collections:
    coll = db[coll_name]
    result = coll.create_index([("deleted_at", 1)], expireAfterSeconds=2592000)
    print(f"{coll_name} için TTL index eklendi: {result}")

print("Tüm TTL indexler başarıyla eklendi!")
