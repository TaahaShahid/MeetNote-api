import logging
from datetime import datetime
from typing import Dict, Any, Optional
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, PyMongoError

from config.settings import settings

logger = logging.getLogger(__name__)


class MongoDBService:
    """Service for handling MongoDB operations"""
    
    def __init__(self):
        self.client: Optional[MongoClient] = None
        self.db = None
        self.collection = None
        self._is_connected = False
    
    def connect(self) -> bool:
        """
        Establish connection to MongoDB
        Returns True if successful, False otherwise
        """
        if not settings.MONGODB_URI:
            logger.warning("MongoDB URI not configured. Database operations will be disabled.")
            return False
        
        try:
            logger.info("Connecting to MongoDB...")
            self.client = MongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000
            )
            
            # Test the connection
            self.client.admin.command('ping')
            
            # Set up database and collection
            self.db = self.client[settings.MONGODB_DB_NAME]
            self.collection = self.db[settings.MONGODB_COLLECTION]
            
            self._is_connected = True
            logger.info(f"Successfully connected to MongoDB database: {settings.MONGODB_DB_NAME}")
            logger.info(f"Collection: {settings.MONGODB_COLLECTION}")
            
            return True
            
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            self._is_connected = False
            return False
        except Exception as e:
            logger.error(f"Unexpected error connecting to MongoDB: {e}")
            self._is_connected = False
            return False
    
    def disconnect(self):
        """Close MongoDB connection"""
        if self.client:
            try:
                self.client.close()
                self._is_connected = False
                logger.info("MongoDB connection closed")
            except Exception as e:
                logger.error(f"Error closing MongoDB connection: {e}")
    
    def is_connected(self) -> bool:
        """Check if MongoDB is connected"""
        return self._is_connected
    
    async def save_processing_result(
        self,
        result: Dict[str, Any],
        filename: str,
        language: Optional[str] = None
    ) -> Optional[str]:
        """
        Save audio processing result to MongoDB
        
        Args:
            result: The processing result dictionary
            filename: Original filename
            language: Language code if specified
            
        Returns:
            The inserted document ID as string, or None if failed
        """
        if not self.is_connected():
            logger.warning("MongoDB not connected. Skipping database save.")
            return None
        
        try:
            # Prepare document with metadata
            document = {
                "filename": filename,
                "language": language,
                "timestamp": datetime.utcnow(),
                "result": result
            }
            
            # Insert into collection
            insert_result = self.collection.insert_one(document)
            doc_id = str(insert_result.inserted_id)
            
            logger.info(f"Saved processing result to MongoDB with ID: {doc_id}")
            return doc_id
            
        except PyMongoError as e:
            logger.error(f"Failed to save to MongoDB: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error saving to MongoDB: {e}")
            return None
    
    def get_result_by_id(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a processing result by document ID"""
        if not self.is_connected():
            return None
        
        try:
            from bson.objectid import ObjectId
            result = self.collection.find_one({"_id": ObjectId(doc_id)})
            if result:
                result["_id"] = str(result["_id"])
            return result
        except Exception as e:
            logger.error(f"Error retrieving document: {e}")
            return None
    
    def get_recent_results(self, limit: int = 10) -> list:
        """Get recent processing results"""
        if not self.is_connected():
            return []
        
        try:
            results = list(
                self.collection.find()
                .sort("timestamp", -1)
                .limit(limit)
            )
            for result in results:
                result["_id"] = str(result["_id"])
            return results
        except Exception as e:
            logger.error(f"Error retrieving recent results: {e}")
            return []


# Global instance
mongodb_service = MongoDBService()
