import asyncio
import httpx

async def test_api():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000") as client:
        # 1. Try logging in
        print("Logging in...")
        login_resp = await client.post("/auth/login", data={
            "username": "admin",
            "password": "admin123"
        })
        print(f"Login response status: {login_resp.status_code}")
        if login_resp.status_code != 200:
            print(f"Error details: {login_resp.text}")
            return
        
        login_data = login_resp.json()
        token = login_data["access_token"]
        print(f"Login successful! Role: {login_data['role']}, Username: {login_data['username']}")
        
        # 2. Get me endpoint
        headers = {"Authorization": f"Bearer {token}"}
        me_resp = await client.get("/auth/me", headers=headers)
        print(f"Me status: {me_resp.status_code}, User details: {me_resp.json()}")
        
        # 3. Get industries endpoint
        ind_resp = await client.get("/industries", headers=headers)
        print(f"Industries status: {ind_resp.status_code}, Found {len(ind_resp.json())} industries")

        # 4. Fetch dashboard reports to make sure no 401 is returned
        stock_resp = await client.get("/reports/stock?industry=", headers=headers)
        print(f"Stock report status: {stock_resp.status_code}, Found {len(stock_resp.json())} items")
        
        low_stock_resp = await client.get("/reports/low-stock", headers=headers)
        print(f"Low stock report status: {low_stock_resp.status_code}, Found {len(low_stock_resp.json())} items")

if __name__ == "__main__":
    asyncio.run(test_api())
