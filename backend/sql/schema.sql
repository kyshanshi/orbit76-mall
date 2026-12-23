SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS cart_items;
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS announcements;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- Users: member and admin accounts, balance, and roles
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,  -- Salted hash, never the password itself
    nickname VARCHAR(64) NOT NULL,
    email VARCHAR(120) NOT NULL,
    phone VARCHAR(32) DEFAULT '',
    avatar VARCHAR(255) DEFAULT '/assets/images/avatar-default.svg',
    address VARCHAR(255) DEFAULT '',
    balance DECIMAL(10, 2) NOT NULL DEFAULT 5000.00,  -- Wallet balance, defaults to 5000 for new users
    role ENUM('user', 'admin') NOT NULL DEFAULT 'user',  -- Role: regular user or admin
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Categories: name, URL slug, and description
CREATE TABLE categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(64) NOT NULL,
    slug VARCHAR(64) NOT NULL UNIQUE,  -- URL slug, e.g. audio
    description VARCHAR(255) DEFAULT ''
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Products: pricing, stock, sales, and specs
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    name VARCHAR(128) NOT NULL,
    subtitle VARCHAR(200) NOT NULL,  -- Short highlight tagline
    description TEXT NOT NULL,
    specs JSON NULL,  -- Technical specs in JSON
    price DECIMAL(10, 2) NOT NULL,
    original_price DECIMAL(10, 2) NOT NULL,  -- List price shown as strikethrough
    stock INT NOT NULL DEFAULT 50,
    sales INT NOT NULL DEFAULT 0,  -- Units sold
    image VARCHAR(255) NOT NULL,
    rating DECIMAL(2, 1) NOT NULL DEFAULT 4.9,  -- Product rating, e.g. 4.9
    badge VARCHAR(32) DEFAULT '',  -- Badge text, e.g. “Best Seller”
    manual_file VARCHAR(128) DEFAULT 'manual_general.txt',  -- Manual filename
    featured TINYINT(1) NOT NULL DEFAULT 0,  -- Featured on home page: 1 yes, 0 no
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Reviews: user ratings and comments
CREATE TABLE reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    user_id INT NOT NULL,
    username VARCHAR(64) NOT NULL,  -- Reviewer username (denormalized to avoid joining users)
    nickname VARCHAR(64) NOT NULL,  -- Reviewer nickname (denormalized)
    rating INT NOT NULL DEFAULT 5,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reviews_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_reviews_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Cart items: products and quantities per user
CREATE TABLE cart_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_cart_user_product (user_id, product_id),  -- One row per user and product
    CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_cart_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Orders: order number, total, status, and shipping info
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(40) NOT NULL UNIQUE,  -- Order number, e.g. NM20261128001
    user_id INT NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'Paid',  -- Order status, defaults to “Paid”
    shipping_name VARCHAR(64) NOT NULL,  -- Recipient name
    shipping_phone VARCHAR(32) NOT NULL,
    shipping_address VARCHAR(255) NOT NULL,
    note VARCHAR(255) DEFAULT '',  -- Order note
    receipt_file VARCHAR(128) DEFAULT '',  -- Digital receipt filename
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Order items: line items purchased in each order
CREATE TABLE order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    product_name VARCHAR(128) NOT NULL,  -- Product name snapshot at checkout
    unit_price DECIMAL(10, 2) NOT NULL,  -- Unit price snapshot at checkout
    quantity INT NOT NULL,
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Announcements: notices shown on home and help pages
CREATE TABLE announcements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(128) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Seed Users: nobody can log in with an empty hash, init_db.py fills in the real ones
INSERT INTO users (username, password_hash, nickname, email, phone, avatar, address, balance, role) VALUES
('admin', '', 'Orbit Ops', 'ops@example.com', '+1-555-0100', '/assets/images/avatar-admin.svg', '18F, Orbit Tower, 1976 Starlight Ave, Nova City, CA, USA', 99999.00, 'admin'),
('alex', '', 'Alex Carter', 'alex.carter@example.com', '+1-555-0101', '/assets/images/avatar-default.svg', 'Apt 802, 27 Maple Hollow St, Fairmont Ridge, WA, USA', 8500.00, 'user'),
('emily', '', 'Emily Stone', 'emily.stone@example.com', '+1-555-0102', '/assets/images/avatar-default.svg', 'Unit 1205, 398 Juniper Rd, Lakeview Falls, OR, USA', 4200.00, 'user'),
('ryan', '', 'Ryan Brooks', 'ryan.brooks@example.com', '+1-555-0103', '/assets/images/avatar-default.svg', '18 Harbor Point Dr, Eastbrook Bay, MA, USA', 6300.00, 'user');

-- Seed Categories
INSERT INTO categories (name, slug, description) VALUES
('Audio', 'audio', 'Hi-Res ANC headphones, Hi-Fi desk speakers, and acoustic gear'),
('Desk Gear', 'workspace', 'Mechanical keyboards, ergonomic mice, monitor lights, and desk essentials'),
('Wearables', 'wearables', 'Titanium smartwatches, fitness bands, and health trackers'),
('Mobility', 'mobility', 'GaN fast chargers, magnetic power banks, and compact travel tech'),
('Imaging', 'imaging', 'Pocket gimbal cameras, portable projectors, and creative gear');

-- Seed Products
INSERT INTO products (category_id, name, subtitle, description, specs, price, original_price, stock, sales, image, rating, badge, manual_file, featured) VALUES
(1, 'NovaPods Studio ANC Headphones', '48dB Adaptive ANC · Spatial Audio · 60h Battery',
 'These over-ear headphones pair custom 40mm titanium-coated composite drivers with a dual-core ANC chip that adapts noise cancellation to subways, cabins, and open offices. An aerospace aluminum headband and slow-rebound protein leather ear cushions stay light and comfortable all day, with seamless dual-device switching and wired lossless audio.',
 JSON_OBJECT('ANC Depth', '48dB Adaptive ANC', 'Drivers', '40mm Titanium-Coated Dynamic', 'Battery Life', '60 hours (ANC off)', 'Bluetooth', 'Bluetooth 5.4 / LDAC', 'Weight', '246g'),
 1299.00, 1599.00, 42, 1286, '/assets/images/prod-headphone.svg', 4.9, 'Best Seller', 'manual_novapods.txt', 1),

(2, 'KeyCraft K75 Pro Aluminum Mechanical Keyboard', 'CNC Aluminum Body · Gasket Mount · Tri-Mode Hot-Swap',
 'CNC-machined from anodized 6063 aerospace aluminum with five-layer acoustic dampening (Poron foam, IXPE switch pad, and PET sheet) for a deep, marbly typing sound. This mechanical keyboard supports Bluetooth 5.3, low-latency 2.4G wireless, and USB-C wired modes, backed by a 4000mAh battery.',
 JSON_OBJECT('Layout', '75% Compact (81 keys)', 'Case Material', '6063 CNC Anodized Aluminum', 'Connectivity', 'Wired / 2.4G / Bluetooth', 'Switches', 'Full Hot-Swap / Starlight Linear', 'Battery', '4000mAh'),
 699.00, 849.00, 68, 954, '/assets/images/prod-keyboard.svg', 4.9, 'New Launch', 'manual_keycraft.txt', 1),

(3, 'AeroWatch S3 Titanium Smartwatch', 'Sapphire Glass · Dual-Band 5-GNSS · 14-Day Battery',
 'Crafted with a sandblasted TC4 aerospace titanium case and a 1.47-inch 2000-nit LTPO AMOLED display that stays crisp in bright sunlight. This smartwatch tracks heart rate, SpO2, sleep breathing, and 120+ workout modes, with 5ATM water resistance for pools and trails.',
 JSON_OBJECT('Case Material', 'TC4 Titanium + Sapphire Glass', 'Display', '1.47" AMOLED 60Hz', 'Positioning', 'L1+L5 Dual-Band 5-GNSS', 'Water Resistance', '5ATM / IP68', 'Battery Life', '14 days'),
 1899.00, 2199.00, 25, 632, '/assets/images/prod-watch.svg', 4.8, 'Top Rated', 'manual_aerowatch.txt', 1),

(4, 'VoltCube 140W GaN Charging Station', '140W PD 3.1 Single-Port · Live Power Display · 4-Port Fast Charge',
 'Built on 3rd-gen GaN architecture, this palm-sized charger delivers up to 140W to power a laptop, tablet, phone, and headphones at once. A 1.3-inch color display shows real-time wattage and temperature, while smart thermal control runs 100 safety checks per second.',
 JSON_OBJECT('Max Output', '140W (PD 3.1)', 'Ports', '3×USB-C + 1×USB-A', 'Display', 'Live Wattage & Temp Color Screen', 'Safety', '3C Certified / OVP & OCP', 'Dimensions', '73×73×31mm'),
 349.00, 429.00, 120, 2410, '/assets/images/prod-charger.svg', 4.9, 'Limited Deal', 'manual_general.txt', 1),

(5, 'LumenMini Portable Laser Projector', 'Native 1080p Full HD · Auto Keystone · Harman Tuned',
 'Powered by a triple-laser light source at 1100 CVIA lumens for vivid cinema color even in dim daylight. Features an integrated 360° gimbal stand for ceiling projection, instant autofocus with obstacle avoidance, and a 38Wh battery for unplugged outdoor movies.',
 JSON_OBJECT('Light Source', 'Triple-Laser', 'Resolution', '1920×1080 (4K Decoding)', 'Brightness', '1100 CVIA Lumens', 'Audio', 'Dual 8W Stereo Bass Chambers', 'Weight', '1.18kg'),
 2499.00, 2899.00, 18, 419, '/assets/images/prod-projector.svg', 4.8, 'Cinema Pick', 'manual_general.txt', 1),

(1, 'SoundBar One Hi-Res Desk Monitors', 'Dual Hi-Res Certified · DSP Sound Tuning · Minimalist Walnut Finish',
 'Active 2.0 studio monitors engineered for near-field desk listening, featuring 1-inch silk-dome tweeters and 3.5-inch carbon-fiber woofers. Supports single-cable USB-C DAC playback, Bluetooth 5.3, and balanced TRS inputs.',
 JSON_OBJECT('Output Power', '60W RMS Continuous', 'Frequency Range', '52Hz - 40kHz', 'Inputs', 'USB-C / Bluetooth / 3.5mm / TRS', 'Cabinet', 'High-Density MDF + Walnut Veneer', 'Certification', 'Dual Hi-Res Audio'),
 899.00, 1099.00, 34, 520, '/assets/images/prod-speaker.svg', 4.9, '', 'manual_general.txt', 0),

(2, 'GlidePro 4K Ultralight Wireless Mouse', '49g Ultralight · PAW3950 Flagship Sensor · 4K Polling Rate',
 'Refined across 16 ergonomic prototypes into a solid 49g shell with a cool-touch grip coating. Equipped with a PAW3950 optical sensor, optical switches, and a magnetic 4K charging dongle for effortless precision in work and gaming.',
 JSON_OBJECT('Sensor', 'PAW3950 30000 DPI', 'Weight', '49g Solid Shell', 'Polling Rate', 'Up to 4000Hz Wireless', 'Switches', '90M-Click Optical', 'Battery Life', 'Approx. 95 hours'),
 329.00, 399.00, 88, 1105, '/assets/images/prod-mouse.svg', 4.8, 'Hot', 'manual_general.txt', 0),

(2, 'HaloBar Pro Smart Monitor Light Bar', 'Zero-Glare Asymmetric Optics · Ra98 CRI · Wireless Dial',
 'Custom full-spectrum LEDs and asymmetric forward optics illuminate your desk and keyboard with zero screen glare. A wireless metal puck provides stepless dimming, color temperature tuning (2700K-6500K), and ambient auto-dimming.',
 JSON_OBJECT('CRI', 'Ra98 Full-Spectrum Eye Care', 'Color Temp', '2700K - 6500K Stepless', 'Control', '2.4G Wireless Metal Dial', 'Monitor Fit', '5mm - 45mm Flat or Curved', 'Power Input', 'USB-C 5V/2A'),
 269.00, 329.00, 95, 1680, '/assets/images/prod-lamp.svg', 4.9, 'Desk Essential', 'manual_general.txt', 0),

(4, 'MagSlim 10000 Slim Magnetic Power Bank', '12.8mm Ultra-Slim · Qi2 15W Certified · Aluminum Cooling Back',
 'High-density silicon-carbon cells inside a cold-forged CNC aluminum shell sit flush on your phone without blocking the camera. Supports Qi2 15W magnetic wireless and 30W bidirectional USB-C fast charging, airline-safe.',
 JSON_OBJECT('Capacity', '10000mAh / 38.5Wh', 'Wireless Charge', 'Qi2 15W Magnetic', 'Wired Output', 'USB-C 30W PD Bidirectional', 'Thickness', '12.8mm', 'Weight', '188g'),
 229.00, 279.00, 150, 3120, '/assets/images/prod-powerbank.svg', 4.7, 'Hot Pick', 'manual_general.txt', 0),

(5, 'PocketGimbal 3 3-Axis Gimbal Camera', '1-Inch Sensor · 4K 120fps · Rotating Touchscreen',
 'Weighing just 175g, it slips effortlessly into a jacket pocket. Pairs a 1-inch CMOS sensor with 3-axis mechanical stabilization, smart face tracking, low-light night mode, and direct wireless mic pairing for instant vlogging.',
 JSON_OBJECT('Sensor', '1-Inch CMOS', 'Video', '4K / 120fps 10-bit D-Log', 'Stabilization', '3-Axis Mechanical Gimbal', 'Screen', '2-Inch Rotating OLED Touch', 'Battery Life', '166 minutes'),
 3299.00, 3599.00, 15, 748, '/assets/images/prod-camera.svg', 4.9, 'Creator Pick', 'manual_general.txt', 1),

(3, 'PulseBand Air Featherlight Fitness Band', '14g Weightless Fit · 24/7 SpO2 & Heart Rate · 21-Day Battery',
 'Features a slim 1.62-inch pill-shaped bezel-less display and comes with both liquid silicone and woven nylon bands. Supports NFC transit and access cards, guided running coaching, and breathing exercises for everyday wellness.',
 JSON_OBJECT('Display', '1.62" AMOLED 60Hz', 'Body Weight', '14g', 'Features', 'Multi-Function NFC / Sleep Stages', 'Water Resistance', '5ATM', 'Battery Life', '21 days'),
 249.00, 299.00, 140, 1890, '/assets/images/prod-band.svg', 4.8, '', 'manual_general.txt', 0),

(4, 'NomadPack 20L Weatherproof Tech Backpack', 'Cordura Fabric · 16-Inch Laptop Sleeve · Magnetic Quick Access',
 'Built for developers and designers on the move, combining rugged 1000D water-repellent fabric with YKK AquaGuard zippers. Modular interior dividers neatly hold a laptop, camera, charging station, and water bottle.',
 JSON_OBJECT('Capacity', '20L Everyday Commute', 'Laptop Fit', 'Up to 16-Inch Laptop', 'Materials', '1000D Water-Repellent Nylon + YKK', 'Carry System', 'Breathable Honeycomb Back Panel', 'Empty Weight', '1.05kg'),
 459.00, 549.00, 52, 645, '/assets/images/prod-backpack.svg', 4.9, 'Fan Favorite', 'manual_general.txt', 0);

-- Seed Reviews
INSERT INTO reviews (product_id, user_id, username, nickname, rating, content) VALUES
(1, 2, 'alex', 'Alex Carter', 5, 'The moment I put these on during my subway commute everything goes quiet. High-pitched voices and low rumble fade out naturally, and the ear cushions stay soft with zero clamping.'),
(1, 3, 'emily', 'Emily Stone', 5, 'Premium build and finish. The silver-gray color matches my laptop nicely, and after a full week of use the battery is still at half!'),
(2, 2, 'alex', 'Alex Carter', 5, 'The all-aluminum chassis feels solid and weighty. The stock Starlight linear switches are smoother than expected, and typing code sounds crisp and soothing like raindrops.'),
(2, 4, 'ryan', 'Ryan Brooks', 5, 'Tri-mode switching is rock solid. Toggling between Mac and Windows takes one shortcut, and the backlight is soft on the eyes.'),
(3, 3, 'emily', 'Emily Stone', 5, 'The titanium case is much lighter than expected. Ran a half marathon over the weekend and the dual-band GPS track was spot on.'),
(4, 4, 'ryan', 'Ryan Brooks', 5, 'Seeing live wattage on the screen is so handy. One charging station handles my MacBook Pro and two phones, keeping the desk clean.'),
(10, 2, 'alex', 'Alex Carter', 5, 'The 1-inch sensor shines in low light, and flipping the screen powers it on instantly. No more lugging a heavy DSLR on trips.');

-- Seed Orders
INSERT INTO orders (order_no, user_id, total_amount, status, shipping_name, shipping_phone, shipping_address, note, receipt_file) VALUES
('NM20261128001', 2, 1998.00, 'Completed', 'Alex Carter', '+1-555-0101', 'Apt 802, 27 Maple Hollow St, Fairmont Ridge, WA, USA', 'Leave in parcel locker on weekdays', 'receipt_NM20261128001.txt'),
('NM20261201002', 3, 1899.00, 'Shipped', 'Emily Stone', '+1-555-0102', 'Unit 1205, 398 Juniper Rd, Lakeview Falls, OR, USA', 'Please ship via express', 'receipt_NM20261201002.txt'),
('NM20261203003', 4, 678.00, 'Paid', 'Ryan Brooks', '+1-555-0103', '18 Harbor Point Dr, Eastbrook Bay, MA, USA', 'Digital invoice needed', 'receipt_NM20261203003.txt');

INSERT INTO order_items (order_id, product_id, product_name, unit_price, quantity) VALUES
(1, 1, 'NovaPods Studio ANC Headphones', 1299.00, 1),
(1, 2, 'KeyCraft K75 Pro Aluminum Mechanical Keyboard', 699.00, 1),
(2, 3, 'AeroWatch S3 Titanium Smartwatch', 1899.00, 1),
(3, 4, 'VoltCube 140W GaN Charging Station', 349.00, 1),
(3, 7, 'GlidePro 4K Ultralight Wireless Mouse', 329.00, 1);

-- Seed Announcements
INSERT INTO announcements (title, content) VALUES
('Winter Tech Refresh: Free Express Next-Day Over $1000', 'Starting today, orders over $1000 at Orbit General Store get a free upgrade to express next-day air delivery plus 30-day price match.'),
('KeyCraft K75 Pro Mechanical Keyboard Batch 2 Restock Notice', 'Anodized Silver and Obsidian Black are back in stock. Every order includes a custom coiled aviator cable and a spare switch sampler pack.'),
('Member After-Sales Service Upgrade Announcement', 'Product manuals can now be downloaded from every product page. Reach out to support or leave a review anytime.');
