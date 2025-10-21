# FastAPI backend + Expo (Expo Router + TypeScript) frontend auth implementation

## Backend: `main.py`


from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, status, Query, requests, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from passlib.context import CryptContext
from jose import JWTError, jwt
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
import json
from typing import List, Dict
import pandas as pd
from fastapi.responses import JSONResponse


#from flask_jwt_extended import jwt_required, get_jwt_identity
DATA_PATH = "inputs/test1.csv"

# SECRET - en dev uniquement
SECRET_KEY = "dev-secret-key-change-me"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24h

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

app = FastAPI()

# Allow CORS depuis le frontend (ajuste en prod)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----- In-memory "DB" -----
class UserInDB(BaseModel):
    id: int
    email: str
    hashed_password: str
    full_name: Optional[str] = None
    plan: Optional[str] = "Free"

# deux utilisateurs hardcodés
users_db = {
    "alice@example.com": UserInDB(
        id=1,
        email="alice@example.com",
        hashed_password=pwd_context.hash("alicepass"),
        full_name="Alice Dupont",
        plan="Free",
    ),
    "bob@example.com": UserInDB(
        id=2,
        email="bob@example.com",
        hashed_password=pwd_context.hash("bobpass"),
        full_name="Bob Martin",
        plan="Premium",
    ),
}

# portfolios (simple dict)
portfolios = {
    1: {"cash": 1200.5, "Stocks": [{"ticker": "AAPL", "qty": 2, "pru": 180.0}],"RE":[{"princpale_res":"1", "m2":"80", "postal_code":"8000","pru":1000000 }] , "total": 1560.5},
    2: {"cash": 5200.0, "stocks": [{"ticker": "TSLA", "qty": 5, "pru": 250.0}], "Crypto": [{"ticker":"BTC", "qty":0.7, "pru":60000}], "total": 6450.0},
}

# ----- Pydantic models -----
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class User(BaseModel):
    id: int
    email: str
    full_name: Optional[str] = None
    plan: Optional[str] = None

# ----- Utils -----

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    print ( "this is the hashed password", pwd_context.hash(password))
    return pwd_context.hash(password)

def authenticate_user1(email: str, password: str) -> Optional[UserInDB]:
    user = get_user_by_email(email)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user
def authenticate_user(email: str, password: str) -> Optional[dict]:
    user = get_user_by_email(email)

    print(user)
    if not user:
        return None
    # La colonne pword contient déjà un hash (si tu stockes en clair, change ça vite 😉)
    get_password_hash(user["pword"])

    if not verify_password(password, user["pword"]):
        return None
    return user  # renvoie un dict SQLite Row (équivalent à UserInDB)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    now = datetime.utcnow()
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=15)
    to_encode.update({"exp": expire, "iat": now})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    print("in get current users now")
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    print("here in def current")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        print("here pay",payload)
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
    user_in_db = users_db.get(token_data.email)
    user_in_db=get_user_by_email(token_data.email)
    print(token_data.email)
    print(user_in_db)
    if user_in_db is None:
        print("here inex")
        raise credentials_exception
    return User(id=user_in_db["uid"], email=user_in_db["email"], full_name=user_in_db["full_name"], plan=user_in_db["plan"])

class AssetCreate(BaseModel):
    asset_id: Optional[float] = None
    asset_type: Optional[str] = None
    name: Optional[str] = None
    symbol_ticker: Optional[str] = None
    isin: Optional[str] = None
    qty: Optional[float] = None
    pru: Optional[float] = None
    principale_res: Optional[int] = 0
    m2: Optional[float] = None
    postal_code: Optional[str] = None
    estimate_user: Optional[float] = None
    rent_income: Optional[float] = None
    fee: Optional[float] = None
    uid:Optional[float] = None



#DB CRUD
DATABASE = "mvpdb.db"

def get_connection(db_name="mvpdb.db"):
    return sqlite3.connect(db_name)

#Table user
def create_user(email, pword, full_name, plan="Free"):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO users (email, pword, full_name, plan) 
        VALUES (?, ?, ?, ?)
    """, (email, pword, full_name, plan))
    conn.commit()
    conn.close()

def get_user_by_email(email: str):
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  # permet d’accéder par nom de colonne
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", (email,))
 
    row = cur.fetchone()
    conn.close()
    print("user from SQLITE",dict(row))
    print("user from SQLITE usesr pword ",row["pword"])

    return row

def update_user_plan(uid, new_plan):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE users SET plan = ? WHERE uid = ?", (new_plan, uid))
    conn.commit()
    conn.close()

def delete_user(uid):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE uid = ?", (uid,))
    conn.commit()
    conn.close()
#portfolio table
def add_asset(uid, asset_id, qty, pru, principale_res=0, m2=None, postal_code=None, estimate_user=None, rent_income=None, fee=None):
    conn = get_connection()
    cur = conn.cursor()
    print("ok untile now")
    cur.execute("""
        INSERT INTO portfolio 
        (uid, asset_id, qty, pru, principale_res, m2, postal_code, estimate_user, rent_income, fee)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (uid, asset_id, qty, pru, principale_res, m2, postal_code, estimate_user, rent_income, fee))
    conn.commit()
    conn.close()

def isnewasset(uid, asset_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT qty, pru FROM portfolio WHERE uid = ? AND asset_id = ?", (uid, asset_id))
    row = cur.fetchone()
    conn.close()
    return row 

def edit_asset_portfolio(uid, asset_id, qty, pru):
    conn = get_connection()
    cur = conn.cursor()

    # Récupérer les valeurs existantes
    cur.execute("SELECT qty, pru FROM portfolio WHERE uid = ? AND asset_id = ?", (uid, asset_id))
    row = cur.fetchone()

    if not row:
        conn.close()
        raise ValueError("Asset introuvable pour mise à jour")

    old_qty, old_pru = float(row[0]), float(row[1])
    new_qty = old_qty + float(qty)
    new_pru = (old_pru * old_qty + float(pru) * float(qty)) / new_qty

    cur.execute("""
        UPDATE portfolio 
        SET qty = ?, pru = ?
        WHERE uid = ? AND asset_id = ?
    """, (new_qty, new_pru, uid, asset_id))

    conn.commit()
    conn.close()


def get_portfolio(uid):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM portfolio WHERE uid = ?", (uid,))
    assets = cur.fetchall()
    conn.close()
    return assets

def update_asset_qty(asset_id, new_qty):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE portfolio SET qty = ? WHERE id = ?", (new_qty, asset_id))
    conn.commit()
    conn.close()

def delete_asset_from_portfolio(id, asset_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM portfolio WHERE uid = ? AND asset_id= ?", (id, asset_id))
    conn.commit()
    conn.close()

#assets_current
def add_asset_value(asset_id, asset_type, name, symbol_ticker, isin, value, source):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO assets_current (asset_id, asset_type, name, symbol_ticker, isin, value, source) 
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (asset_id, asset_type, name, symbol_ticker, isin, value, source))
    conn.commit()
    conn.close()

def get_asset_value(asset_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM assets_current WHERE asset_id = ?", (asset_id,))
    value = cur.fetchone()
    conn.close()
    return value

def update_asset_value(asset_id, new_value):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE assets_current SET value = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (new_value, asset_id))
    conn.commit()
    conn.close()

def delete_asset_value(asset_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM assets_current WHERE id = ?", (asset_id,))
    conn.commit()
    conn.close()

def get_porfolio_evaluated(user_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
    SELECT ac.asset_type,p.asset_id, ac.name, p.qty,  p.pru as price_buy, ac.value
    FROM portfolio p
    LEFT JOIN assets_current ac ON p.asset_id = ac.asset_id
    WHERE p.uid = ?
""",(user_id,) )
    all = cur.fetchall()
    conn.commit()
    conn.close()
    return all

#-------calculs and methods--------

def get_roi_sum_and_percent(buy_price, current_price):
    roi_sum=current_price-buy_price
    roi_percent=roi_sum*100/buy_price
    return(roi_sum, roi_percent)




# ----- Routes -----

@app.post("/auth/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    # OAuth2PasswordRequestForm gives `username` and `password` fields
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["email"]},  # ⚠️ accès au champ via dict
        expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/users/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user


@app.get("/users/me/portfolio")
async def read_my_portfolio(current_user: User = Depends(get_current_user)):
    p = get_portfolio(current_user.id)
    
    all=get_porfolio_evaluated(current_user.id)
    return_array=[]
    for row in all:
        if row[0]!="Cash":
            buy_price = row[4]          # 6e colonne
            current_price = row[5]      # 7e colonne

            roi_sum, roi_percent = get_roi_sum_and_percent(buy_price, current_price)

            print("roi for row nb", roi_sum, roi_percent, row)
            if row[3]!="" and row[3]!=1:
                roi_sum=roi_sum*row[3]
        if row[0]=="Cash":
            current_price=row[4]
            roi_percent=0
            roi_sum=0

        
        tot_value_on_asset=row[3]*current_price
        return_array.append({
            "asset_type": row[0],
            "asset_id": row[1],
            "asset_name": row[2],
            "asset_tot": tot_value_on_asset,
            "roi_percent": round(roi_percent, 3),
            "roi_sum": round(roi_sum, 3)
        })
        roi_percent=0
        roi_sum=0
    print("the answer would be",return_array)     

    json_result = json.dumps(return_array, indent=4, ensure_ascii=False)
    print("json_result",json_result)
    p=return_array
    if p is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return p


@app.get("/stocks_minimal", response_model=List[Dict])
def get_stocks_minimal():
    """Renvoie toutes les lignes de type 'Stocks' avec 4 colonnes."""
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("""
SELECT asset_id, symbol_ticker, isin, name
FROM assets_current
WHERE asset_type IN ('Stocks', 'ETF', 'Crypto', 'Index Fund');

    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

@app.post("/add_stock1")
async def create_asset(asset: AssetCreate):
    """
    Reçoit un JSON du frontend et ajoute un asset pour l'utilisateur connecté.
    """
    try:
        '''user_id = current_user["id"]  # récupéré depuis le token
        '''
        print("this is asset",asset)
        add_asset(
            uid=asset.uid,
            asset_id=asset.asset_id,
            qty=asset.qty,
            pru=asset.pru
        )

        return {"message": "Asset ajouté avec succès"}

    except Exception as e:
        print("Erreur ajout asset:", e)
        raise HTTPException(status_code=500, detail=str(e))
    

@app.post("/add_stock")
async def create_asset(asset: AssetCreate):
    """
    Reçoit un JSON du frontend et ajoute ou met à jour un asset pour l'utilisateur.
    """
    try:
        # Vérifier si l’asset existe déjà pour cet utilisateur
        existing_asset = isnewasset(asset.uid, asset.asset_id)

        if existing_asset:
            # Si existe, on met à jour
            edit_asset_portfolio(
                uid=asset.uid,
                asset_id=asset.asset_id,
                qty=asset.qty,
                pru=asset.pru
            )
            message = "Asset mis à jour avec succès"
        else:
            # Sinon, on ajoute
            add_asset(
                uid=asset.uid,
                asset_id=asset.asset_id,
                qty=asset.qty,
                pru=asset.pru
            )
            message = "Asset ajouté avec succès"

        return {"message": message}

    except Exception as e:
        print("Erreur ajout/mise à jour asset:", e)
        raise HTTPException(status_code=500, detail=str(e))




@app.post("/delete_stock")
async def create_asset(asset: AssetCreate):
    try:
        '''user_id = current_user["id"]  # récupéré depuis le token
        '''
    
        print("this is asset",asset)
        delete_asset_from_portfolio(
            uid="id",
            asset_id=asset.asset_id
        )

        return {"message": "Asset deleted avec succès"}

    except Exception as e:
        print("Erreur deleting asset:", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/public/users")
async def list_public_users():
    # Endpoint public pour voir users (utile en dev)
    return [{"email": u.email, "id": u.id, "full_name": u.full_name} for u in users_db.values()]


## Back
####routes diagrams:
def load_data():
    df = pd.read_csv(DATA_PATH)
    return df

@app.get("/data/sankey1")
def sankey_data():
    return [
        {
            "type": "sankey",
            "node": {"label": ["Source", "Target"], "color": ["blue", "orange"]},
            "link": {"income": [0], "target": [1], "value": [8]}
        }
    ]
@app.get("/data/sankey")
def sankey_data():
    df = load_data()

    # Crée les listes uniques de sources et cibles
    income_cats = df[df["Type"] == "Income"]["Category"].unique().tolist()
    expense_cats = df[df["Type"] == "Dépense"]["Category"].unique().tolist()

    # Nœuds = catégories de revenus + catégories de dépenses
    nodes = income_cats + expense_cats
    node_indices = {name: i for i, name in enumerate(nodes)}

    links = {
        "source": [],
        "target": [],
        "value": [],
    }

    # Chaque sous-catégorie de revenu va vers chaque catégorie de dépense selon montant total
    for _, row in df.iterrows():
        if row["Type"] == "Income":
            # On peut relier revenus -> "Budget total" (optionnel)
            continue
        else:
            # Relier toutes les sources Income vers les dépenses
            total_income = df[df["Type"] == "Income"]["Amount"].sum()
            ratio = row["Amount"] / total_income
            links["source"].append(0)  # par ex., le premier nœud de revenu
            links["target"].append(node_indices[row["Category"]])
            links["value"].append(row["Amount"])

    sankey_json = [
        {
            "type": "sankey",
            "node": {"label": nodes},
            "link": links,
        }
    ]

    return JSONResponse(content=sankey_json)


@app.get("/data/pie/expenses")
def pie_expenses():
    df = load_data()
    df_exp = df[df["Type"] == "Dépense"]
    grouped = df_exp.groupby("Category")["Amount"].sum().reset_index()

    pie_data = {
        "type": "pie",
        "labels": grouped["Category"].tolist(),
        "values": grouped["Amount"].tolist(),
    }

    return JSONResponse(content=pie_data)