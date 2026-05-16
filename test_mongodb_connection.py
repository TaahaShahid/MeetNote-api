#!/usr/bin/env python3
"""
MongoDB Connection Troubleshooting Script
Run this to test and diagnose MongoDB Atlas connection issues
"""

from pymongo import MongoClient
from dotenv import load_dotenv
import os
import sys

load_dotenv()

def test_connection(uri):
    """Test MongoDB connection"""
    try:
        print("🔗 Testing connection...")
        client = MongoClient(uri, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000)
        result = client.admin.command('ping')
        print("✅ Successfully connected to MongoDB!")
        print(f"   Ping result: {result}")
        
        # List databases
        dbs = client.list_database_names()
        print(f"   Available databases: {', '.join(dbs[:5])}")
        
        client.close()
        return True
    except Exception as e:
        print(f"❌ Connection failed: {str(e)}")
        return False

def main():
    uri = os.getenv("MONGODB_URI")
    
    if not uri:
        print("❌ MONGODB_URI not found in .env file")
        sys.exit(1)
    
    print("=" * 60)
    print("MongoDB Connection Test")
    print("=" * 60)
    print(f"Connection String: {uri[:50]}...")
    print()
    
    if test_connection(uri):
        print("\n✅ All set! Your MongoDB connection is working.")
        sys.exit(0)
    else:
        print("\n" + "=" * 60)
        print("⚠️  TROUBLESHOOTING GUIDE")
        print("=" * 60)
        print("""
1. **Check IP Whitelist in MongoDB Atlas:**
   - Go to: https://cloud.mongodb.com
   - Select your cluster → Network Access
   - Add your current IP address or 0.0.0.0/0 (for development)
   - Wait 1-2 minutes for changes to take effect

2. **Verify Database User:**
   - Go to: https://cloud.mongodb.com
   - Select your cluster → Database Access
   - Ensure 'MeetNote_dev' user exists
   - Click Edit → make sure user has proper role
   - Recommended: Atlas Admin (for development)

3. **Check Credentials:**
   - Verify username: MeetNote_dev
   - Verify password: qaHtf5AZxzTOKIoM
   - If you forgot, delete and create a new user

4. **Test Directly in MongoDB Atlas:**
   - Go to your cluster in MongoDB Atlas
   - Click "Connect"
   - Choose "Drivers" → Python
   - Copy the connection string and verify it matches

5. **If still failing:**
   - Try: mongodb://MeetNote_dev:qaHtf5AZxzTOKIoM@localhost:27017/admin
   - (This is for local MongoDB, not Atlas)
        """)
        sys.exit(1)

if __name__ == "__main__":
    main()
