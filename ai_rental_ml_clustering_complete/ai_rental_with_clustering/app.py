from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os
import pandas as pd
from datetime import datetime
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import json

app = Flask(__name__)
app.secret_key = "ai-rental-ml-clustering-secret-2025"

# Database configuration
basedir = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(basedir, 'rental_ml.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user')
    credits = db.Column(db.Integer, default=100)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class UserLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    action = db.Column(db.String(50))
    detail = db.Column(db.String(200))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

class Listing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(100))
    area = db.Column(db.String(200))
    price = db.Column(db.Float)
    owner_name = db.Column(db.String(100))
    owner_contact = db.Column(db.String(50))
    bedrooms = db.Column(db.Integer)
    bathrooms = db.Column(db.Integer)
    size_sqft = db.Column(db.Float)
    furnished = db.Column(db.Boolean)
    age_years = db.Column(db.Float)
    amenities = db.Column(db.String(500))
    description = db.Column(db.String(1000))
    ac_type = db.Column(db.String(50))
    cluster_id = db.Column(db.Integer, default=0)
    cluster_label = db.Column(db.String(100))

# Machine Learning Clustering Functions
def perform_clustering():
    """
    Perform K-Means clustering on property listings
    Cluster based on: price, bedrooms, bathrooms, size, age
    """
    try:
        listings = Listing.query.all()
        if len(listings) < 3:
            print("Not enough data for clustering")
            return

        # Prepare data for clustering
        data = []
        for listing in listings:
            data.append([
                listing.price,
                listing.bedrooms,
                listing.bathrooms,
                listing.size_sqft,
                listing.age_years,
                1 if listing.furnished else 0,
                1 if listing.ac_type == 'AC' else 0
            ])

        df = pd.DataFrame(data, columns=['price', 'bedrooms', 'bathrooms', 'size_sqft', 
                                         'age_years', 'furnished', 'ac'])

        # Normalize the features
        scaler = StandardScaler()
        scaled_data = scaler.fit_transform(df)

        # Perform K-Means clustering (4 clusters: Budget, Mid-Range, Premium, Luxury)
        n_clusters = min(4, len(listings))
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        clusters = kmeans.fit_predict(scaled_data)

        # Assign cluster labels based on average price
        cluster_prices = []
        for i in range(n_clusters):
            cluster_mask = clusters == i
            avg_price = df[cluster_mask]['price'].mean()
            cluster_prices.append((i, avg_price))

        cluster_prices.sort(key=lambda x: x[1])

        cluster_labels = {
            0: 'Budget Friendly',
            1: 'Mid-Range Value',
            2: 'Premium Quality',
            3: 'Luxury Elite'
        }

        cluster_mapping = {}
        for idx, (cluster_id, _) in enumerate(cluster_prices):
            if idx < len(cluster_labels):
                cluster_mapping[cluster_id] = (idx, cluster_labels[idx])

        # Update database with cluster information
        for idx, listing in enumerate(listings):
            original_cluster = clusters[idx]
            if original_cluster in cluster_mapping:
                new_cluster_id, label = cluster_mapping[original_cluster]
                listing.cluster_id = new_cluster_id
                listing.cluster_label = label

        db.session.commit()
        print(f"✅ Clustering completed: {n_clusters} clusters created")

        return True

    except Exception as e:
        print(f"Clustering error: {str(e)}")
        return False

def get_cluster_statistics():
    """Get statistics for each cluster"""
    try:
        clusters = {}
        for i in range(4):
            cluster_label = ['Budget Friendly', 'Mid-Range Value', 'Premium Quality', 'Luxury Elite'][i]
            listings = Listing.query.filter_by(cluster_id=i).all()

            if listings:
                prices = [l.price for l in listings]
                sizes = [l.size_sqft for l in listings]

                clusters[cluster_label] = {
                    'count': len(listings),
                    'avg_price': round(np.mean(prices), 2),
                    'min_price': min(prices),
                    'max_price': max(prices),
                    'avg_size': round(np.mean(sizes), 2)
                }

        return clusters
    except Exception as e:
        print(f"Statistics error: {str(e)}")
        return {}

# Routes
@app.route('/')
def index():
    if "user_id" not in session:
        return redirect(url_for('login'))

    cities = db.session.query(Listing.city).distinct().all()
    city_list = [city[0] for city in cities]
    city_list.sort()

    # Get cluster statistics
    cluster_stats = get_cluster_statistics()

    return render_template('index.html', cities=city_list, 
                         username=session.get('username'),
                         cluster_stats=cluster_stats)

@app.route('/search', methods=['POST'])
def search():
    if "user_id" not in session:
        return redirect(url_for('login'))

    city = request.form.get('city', '').strip()
    cluster_filter = request.form.get('cluster_filter', '').strip()
    location_search = request.form.get('location_search', '').strip()

    if not city and not location_search:
        flash("Please enter a city name or use location search", "error")
        return redirect(url_for('index'))

    search_term = city if city else location_search

    # Base query
    query = Listing.query.filter(Listing.city.ilike(f"%{search_term}%"))

    # Apply cluster filter if specified
    if cluster_filter:
        cluster_map = {
            'budget': 0,
            'mid-range': 1,
            'premium': 2,
            'luxury': 3
        }
        if cluster_filter.lower() in cluster_map:
            query = query.filter_by(cluster_id=cluster_map[cluster_filter.lower()])

    listings = query.all()

    try:
        search_type = "location" if location_search else "manual"
        cluster_info = f" - {cluster_filter}" if cluster_filter else ""
        log = UserLog(user_id=session["user_id"], action="search", 
                     detail=f"{search_type}: {search_term}{cluster_info}")
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print(f"Logging error: {e}")

    return render_template('results.html', listings=listings, city=search_term, 
                         username=session.get('username'),
                         cluster_filter=cluster_filter)

@app.route('/filter_ac', methods=['POST'])
def filter_ac():
    if "user_id" not in session:
        return redirect(url_for('login'))

    city = request.form.get('city', '').strip()
    ac_type = request.form.get('ac_type', '').strip()

    if not city:
        flash("Invalid search parameters", "error")
        return redirect(url_for('index'))

    if ac_type == 'AC':
        listings = Listing.query.filter(
            Listing.city.ilike(f"%{city}%"),
            Listing.ac_type == 'AC'
        ).all()
        filter_text = f"AC houses in {city}"
    else:
        listings = Listing.query.filter(
            Listing.city.ilike(f"%{city}%"),
            Listing.ac_type == 'Non-AC'
        ).all()
        filter_text = f"Non-AC houses in {city}"

    try:
        log = UserLog(user_id=session["user_id"], action="filter", detail=f"{ac_type} - {city}")
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print(f"Logging error: {e}")

    return render_template('results.html', listings=listings, city=filter_text, 
                         username=session.get('username'), show_filter=False)

# Geolocation API
@app.route('/api/location-search', methods=['POST'])
def location_search():
    if "user_id" not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    try:
        data = request.get_json()
        latitude = data.get('latitude')
        longitude = data.get('longitude')

        if not latitude or not longitude:
            return jsonify({'error': 'Coordinates required'}), 400

        city_coords = {
            'Hyderabad': (17.3850, 78.4867),
            'Vijayawada': (16.5062, 80.6480),
            'Guntur': (16.3067, 80.4365),
            'Tirupati': (13.6288, 79.4192),
            'Nellore': (14.4426, 79.9865),
            'Warangal': (17.9784, 79.6003),
            'Kurnool': (15.8281, 78.0373),
            'Anantapur': (14.6819, 77.6006),
            'Rajahmundry': (17.0005, 81.8040),
            'Vizianagaram': (18.1124, 83.3956),
            'Kadapa': (14.4673, 78.8241),
            'Nizamabad': (18.6725, 78.0941),
            'Karimnagar': (18.4386, 79.1288),
            'Khammam': (17.2473, 80.1514),
            'Mahbubnagar': (16.7393, 77.9910)
        }

        min_distance = float('inf')
        nearest_city = 'Hyderabad'

        user_lat, user_lon = float(latitude), float(longitude)

        for city, (city_lat, city_lon) in city_coords.items():
            distance = ((user_lat - city_lat) ** 2 + (user_lon - city_lon) ** 2) ** 0.5
            if distance < min_distance:
                min_distance = distance
                nearest_city = city

        return jsonify({
            'success': True,
            'city': nearest_city,
            'coordinates': {'lat': latitude, 'lon': longitude}
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ML Analytics Route
@app.route('/ml_analytics')
def ml_analytics():
    if "user_id" not in session:
        return redirect(url_for('login'))

    cluster_stats = get_cluster_statistics()

    # Get cluster distribution
    cluster_distribution = {}
    for i in range(4):
        label = ['Budget Friendly', 'Mid-Range Value', 'Premium Quality', 'Luxury Elite'][i]
        count = Listing.query.filter_by(cluster_id=i).count()
        cluster_distribution[label] = count

    return render_template('ml_analytics.html', 
                         cluster_stats=cluster_stats,
                         cluster_distribution=cluster_distribution,
                         username=session.get('username'))

# Authentication routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == "POST":
        try:
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')

            if not email or not password:
                flash("Email and password are required", "error")
                return render_template('login.html')

            user = User.query.filter_by(email=email).first()

            if user and check_password_hash(user.password, password):
                session.clear()
                session['user_id'] = user.id
                session['username'] = user.username
                session['role'] = user.role

                try:
                    log = UserLog(user_id=user.id, action="login", detail="user login")
                    db.session.add(log)
                    db.session.commit()
                except Exception as e:
                    print(f"Logging error: {e}")

                flash(f"Welcome {user.username}!", "success")
                return redirect(url_for('index'))
            else:
                flash("Invalid email or password", "error")

        except Exception as e:
            flash("Login failed. Please try again.", "error")

    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == "POST":
        try:
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            confirm = request.form.get('confirm', '')

            if not all([username, email, password, confirm]):
                flash("All fields are required", "error")
                return render_template('register.html')

            if password != confirm:
                flash("Passwords do not match", "error")
                return render_template('register.html')

            if len(password) < 6:
                flash("Password must be at least 6 characters", "error")
                return render_template('register.html')

            if User.query.filter_by(email=email).first():
                flash("Email already registered", "error")
                return render_template('register.html')

            if User.query.filter_by(username=username).first():
                flash("Username already taken", "error")
                return render_template('register.html')

            hashed = generate_password_hash(password, method='pbkdf2:sha256')
            user = User(username=username, email=email, password=hashed)
            db.session.add(user)
            db.session.commit()

            flash("Registration successful! Please login.", "success")
            return redirect(url_for('login'))

        except Exception as e:
            db.session.rollback()
            flash("Registration failed. Please try again.", "error")

    return render_template('register.html')

@app.route('/logout')
def logout():
    if "user_id" in session:
        try:
            log = UserLog(user_id=session["user_id"], action="logout", detail="user logout")
            db.session.add(log)
            db.session.commit()
        except Exception as e:
            print(f"Logout logging error: {e}")

    session.clear()
    flash("You have been logged out successfully", "success")
    return redirect(url_for('login'))

# Admin routes
@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        flash("Access denied. Admin privileges required.", "error")
        return redirect(url_for('login'))

    try:
        users = User.query.all()
        logs = UserLog.query.order_by(UserLog.timestamp.desc()).limit(50).all()

        total_users = len(users)
        total_logins = UserLog.query.filter_by(action='login').count()
        total_searches = UserLog.query.filter_by(action='search').count()

        # Get cluster statistics for admin
        cluster_stats = get_cluster_statistics()

        return render_template('admin_dashboard.html', 
                             users=users, 
                             logs=logs,
                             total_users=total_users,
                             total_logins=total_logins,
                             total_searches=total_searches,
                             cluster_stats=cluster_stats,
                             username=session.get('username'))
    except Exception as e:
        flash("Error loading admin dashboard", "error")
        return redirect(url_for('index'))

@app.route('/admin/add_user', methods=['GET', 'POST'])
def admin_add_user():
    if session.get('role') != 'admin':
        flash("Access denied", "error")
        return redirect(url_for('login'))

    if request.method == "POST":
        try:
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            role = request.form.get('role', 'user')
            credits = int(request.form.get('credits', 100))

            if not username or not email or not password:
                flash("All fields are required", "error")
                return render_template('admin_add_user.html', username=session.get('username'))

            if User.query.filter_by(email=email).first():
                flash("Email already exists", "error")
            elif User.query.filter_by(username=username).first():
                flash("Username already exists", "error")
            else:
                hashed = generate_password_hash(password, method='pbkdf2:sha256')
                user = User(username=username, email=email, password=hashed, role=role, credits=credits)
                db.session.add(user)
                db.session.commit()
                flash("User added successfully!", "success")
                return redirect(url_for('admin_dashboard'))

        except Exception as e:
            db.session.rollback()
            flash("Error adding user", "error")

    return render_template('admin_add_user.html', username=session.get('username'))

@app.route('/admin/edit_user/<int:user_id>', methods=['GET', 'POST'])
def admin_edit_user(user_id):
    if session.get('role') != 'admin':
        flash("Access denied", "error")
        return redirect(url_for('login'))

    user = User.query.get_or_404(user_id)

    if request.method == "POST":
        try:
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            role = request.form.get('role', 'user')
            credits = int(request.form.get('credits', 0))
            new_password = request.form.get('new_password', '').strip()

            if not username or not email:
                flash("Username and email are required", "error")
                return render_template('admin_edit_user.html', user=user, username=session.get('username'))

            user.username = username
            user.email = email
            user.role = role
            user.credits = credits

            if new_password and len(new_password) >= 6:
                user.password = generate_password_hash(new_password, method='pbkdf2:sha256')

            db.session.commit()
            flash("User updated successfully!", "success")
            return redirect(url_for('admin_dashboard'))

        except Exception as e:
            db.session.rollback()
            flash("Error updating user", "error")

    return render_template('admin_edit_user.html', user=user, username=session.get('username'))

@app.route('/admin/delete_user/<int:user_id>')
def admin_delete_user(user_id):
    if session.get('role') != 'admin':
        flash("Access denied", "error")
        return redirect(url_for('login'))

    try:
        user = User.query.get_or_404(user_id)
        if user.id == session['user_id']:
            flash("You cannot delete your own account!", "error")
        else:
            UserLog.query.filter_by(user_id=user.id).delete()
            db.session.delete(user)
            db.session.commit()
            flash("User deleted successfully!", "success")
    except Exception as e:
        db.session.rollback()
        flash("Error deleting user", "error")

    return redirect(url_for('admin_dashboard'))

# Initialize database
def init_database():
    with app.app_context():
        try:
            if not os.path.exists(db_path):
                print("🔧 Creating database...")
                db.create_all()

                # Create admin user
                admin_user = User(
                    username='admin',
                    email='admin@site.com',
                    password=generate_password_hash('admin123', method='pbkdf2:sha256'),
                    role='admin',
                    credits=1000
                )
                db.session.add(admin_user)

                # Load CSV data
                csv_path = os.path.join(basedir, 'listings.csv')
                if os.path.exists(csv_path):
                    try:
                        df = pd.read_csv(csv_path)
                        for _, row in df.iterrows():
                            record = Listing(
                                city=row['city'],
                                area=row['area'],
                                price=row['price'],
                                owner_name=row['owner_name'],
                                owner_contact=row['owner_contact'],
                                bedrooms=row['bedrooms'],
                                bathrooms=row['bathrooms'],
                                size_sqft=row['size_sqft'],
                                furnished=bool(row['furnished']),
                                age_years=row['age_years'],
                                amenities=row['amenities'],
                                description=row['description'],
                                ac_type=row['ac_type']
                            )
                            db.session.add(record)
                        print(f"✅ Loaded {len(df)} property listings")
                    except Exception as e:
                        print(f"Error loading CSV: {e}")

                db.session.commit()

                # Perform clustering after loading data
                print("🤖 Performing machine learning clustering...")
                perform_clustering()

                print("✅ Database initialized with ML clustering")
            else:
                print("✅ Database exists")

        except Exception as e:
            print(f"Database initialization error: {str(e)}")

if __name__ == '__main__':
    init_database()
    print("=" * 60)
    print("🚀 AI Rental Discovery with ML Clustering")
    print("=" * 60)
    print("🌐 Access at: http://localhost:5000")
    print("👤 Admin: admin@site.com / admin123")
    print("📍 Geolocation: Click 'Use My Location' button")
    print("🤖 ML Clustering: Properties categorized into 4 clusters")
    print("📊 View Analytics: /ml_analytics route")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)
