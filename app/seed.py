import logging
from decimal import Decimal
from sqlalchemy.orm import Session
from app.db import engine, SessionLocal, Base
from app.models import (
    User, UserProfile, SkinProfile, ProductCategory, Product, Ingredient,
    ProductIngredient, SkinAnalysis, SkinFeature, EnvironmentContext, Routine, Recommendation
)
from app.auth import hash_password

logger = logging.getLogger("derma.seed")

def seed_database():
    """Initializes tables and seeds full skincare catalog, ingredients, and demo user."""
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()

    try:
        # 1. Product Categories
        categories_data = [
            {"id": 1, "name": "Cleanser", "step_order": 1, "description": "Removes dirt, excess sebum, and impurities"},
            {"id": 2, "name": "Toner", "step_order": 2, "description": "Balances skin pH and prepares surface for actives"},
            {"id": 3, "name": "Serum", "step_order": 3, "description": "High-concentration actives targeting specific concerns"},
            {"id": 4, "name": "Moisturizer", "step_order": 4, "description": "Hydrates skin and supports stratum corneum barrier integrity"},
            {"id": 5, "name": "Sunscreen", "step_order": 5, "description": "Protects skin against harmful UVA/UVB ultraviolet radiation"}
        ]

        cat_map = {}
        for c_data in categories_data:
            cat = db.query(ProductCategory).filter(ProductCategory.name == c_data["name"]).first()
            if not cat:
                cat = ProductCategory(name=c_data["name"], step_order=c_data["step_order"], description=c_data["description"])
                db.add(cat)
                db.flush()
            cat_map[c_data["name"]] = cat

        # 2. Key Dermatological Ingredients
        ingredients_data = [
            {"inci_name": "Ceramide NP", "common_name": "Ceramide", "function_description": "Stratum corneum lipid barrier replenishment and TEWL reduction", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Niacinamide", "common_name": "Vitamin B3", "function_description": "Sebum regulation, redness reduction, pore minimizing, barrier enhancement", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Salicylic Acid", "common_name": "BHA Exfoliant", "function_description": "Lipid-soluble pore penetration, comedone clearance, anti-inflammatory", "comedogenic": 0, "irritancy": 1},
            {"inci_name": "Sodium Hyaluronate", "common_name": "Hyaluronic Acid", "function_description": "Multi-depth humectant hydration, binding up to 1000x water weight", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Centella Asiatica Leaf Extract", "common_name": "Cica", "function_description": "Madecassoside-rich wound healing, barrier calming, anti-erythema", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Zinc PCA", "common_name": "Zinc Salt", "function_description": "Sebum suppression, DHT inhibition, antimicrobial against C. acnes", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Glycolic Acid", "common_name": "AHA Exfoliant", "function_description": "Superficial epidermal cell turnover, keratolytic smoothing", "comedogenic": 0, "irritancy": 2},
            {"inci_name": "Snail Secretion Filtrate", "common_name": "Snail Mucin", "function_description": "Glycosaminoglycans hydration, collagen support, tissue repair", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Camellia Sinensis Leaf Extract", "common_name": "Green Tea Extract", "function_description": "EGCG polyphenol antioxidant, sebum calming, photoprotection support", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Zinc Oxide", "common_name": "Mineral UV Filter", "function_description": "Broad-spectrum physical UVA/UVB reflection, non-irritating", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Panthenol", "common_name": "Pro-Vitamin B5", "function_description": "Cellular proliferation, barrier soothing, moisture retention", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Glycerin", "common_name": "Glycerin", "function_description": "Skin-identical natural humectant, stratum corneum hydration", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Fragrance / Parfum", "common_name": "Artificial Fragrance", "function_description": "Aromatic scent additive; common contact allergen and sensitizer", "comedogenic": 0, "irritancy": 3},
            {"inci_name": "Isopropyl Myristate", "common_name": "Isopropyl Myristate", "function_description": "Emollient ester, highly comedogenic, triggers follicular clogging", "comedogenic": 5, "irritancy": 2},
            {"inci_name": "Betaine Salicylate", "common_name": "Gentle BHA", "function_description": "Mild keratolytic exfoliant derived from sugar beet", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Ectoin", "common_name": "Ectoin", "function_description": "Extremolyte osmotic cell shield, environmental stress protection", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Oryza Sativa (Rice) Bran Extract", "common_name": "Rice Extract", "function_description": "Flavonoid brightening, barrier nourishment, soothing", "comedogenic": 0, "irritancy": 0},
            {"inci_name": "Tocopherol", "common_name": "Vitamin E", "function_description": "Lipophilic antioxidant preventing lipid peroxidation", "comedogenic": 1, "irritancy": 0}
        ]

        ing_map = {}
        for i_data in ingredients_data:
            ing = db.query(Ingredient).filter(Ingredient.inci_name == i_data["inci_name"]).first()
            if not ing:
                ing = Ingredient(
                    inci_name=i_data["inci_name"],
                    common_name=i_data["common_name"],
                    function_description=i_data["function_description"],
                    comedogenic_rating=i_data["comedogenic"],
                    irritancy_rating=i_data["irritancy"],
                    is_active=True
                )
                db.add(ing)
                db.flush()
            ing_map[i_data["inci_name"]] = ing

        # 3. Verify / Link Products to Ingredients
        product_mappings = {
            "CeraVe Hydrating Cleanser": ["Ceramide NP", "Sodium Hyaluronate", "Glycerin"],
            "CeraVe Foaming Facial Cleanser": ["Ceramide NP", "Niacinamide", "Sodium Hyaluronate"],
            "CeraVe PM Facial Moisturizing Lotion": ["Ceramide NP", "Niacinamide", "Sodium Hyaluronate", "Glycerin"],
            "CeraVe AM Facial Moisturizing Lotion SPF 30": ["Ceramide NP", "Niacinamide", "Zinc Oxide"],
            "Cetaphil Gentle Skin Cleanser": ["Glycerin", "Panthenol"],
            "La Roche-Posay Toleriane Hydrating Gentle Cleanser": ["Ceramide NP", "Panthenol", "Glycerin"],
            "La Roche-Posay Toleriane Double Repair Moisturizer": ["Ceramide NP", "Niacinamide", "Glycerin"],
            "La Roche-Posay Anthelios Ultra Light Fluid SPF 60": ["Zinc Oxide", "Tocopherol"],
            "Neutrogena Hydro Boost Water Gel": ["Sodium Hyaluronate", "Glycerin"],
            "Neutrogena Hydro Boost Hyaluronic Acid Serum": ["Sodium Hyaluronate", "Glycerin", "Panthenol"],
            "Neutrogena Hydro Boost Cleanser Water Gel": ["Sodium Hyaluronate", "Glycerin"],
            "COSRX Low pH Good Morning Gel Cleanser": ["Betaine Salicylate", "Camellia Sinensis Leaf Extract"],
            "COSRX Advanced Snail 96 Mucin Power Essence": ["Snail Secretion Filtrate", "Sodium Hyaluronate", "Panthenol"],
            "Beauty of Joseon Green Plum Refreshing Cleanser": ["Glycerin", "Rice Bran Extract" if "Rice Bran Extract" in ing_map else "Glycerin"],
            "Beauty of Joseon Relief Sun SPF50+ PA++++": ["Oryza Sativa (Rice) Bran Extract", "Niacinamide", "Glycerin"],
            "Minimalist Niacinamide 10% + Zinc": ["Niacinamide", "Zinc PCA"],
            "Minimalist Salicylic Acid 2% Serum": ["Salicylic Acid", "Glycerin"],
            "Minimalist Hyaluronic Acid 2% Serum": ["Sodium Hyaluronate", "Glycerin", "Panthenol"],
            "Plum Green Tea Pore Cleansing Face Wash": ["Camellia Sinensis Leaf Extract", "Glycolic Acid"],
            "Dot & Key Barrier Repair Moisturizer": ["Ceramide NP", "Ectoin", "Sodium Hyaluronate"]
        }

        for prod_name, ings in product_mappings.items():
            prod = db.query(Product).filter(Product.name == prod_name).first()
            if prod:
                for ing_name in set(ings):
                    if ing_name in ing_map:
                        ing_obj = ing_map[ing_name]
                        existing_link = db.query(ProductIngredient).filter(
                            ProductIngredient.product_id == prod.id,
                            ProductIngredient.ingredient_id == ing_obj.id
                        ).first()
                        if not existing_link:
                            link = ProductIngredient(
                                product_id=prod.id,
                                ingredient_id=ing_obj.id,
                                is_key_ingredient=True
                            )
                            db.add(link)

        # 4. Ready-to-Demo User Account
        demo_email = "demo@derma.com"
        demo_user = db.query(User).filter(User.email == demo_email).first()
        if not demo_user:
            demo_user = User(
                email=demo_email,
                password_hash=hash_password("demo123"),
                full_name="Alex Rivera (FYP Review Demo)",
                role="ROLE_USER",
                is_active=True
            )
            db.add(demo_user)
            db.flush()

            # Profile
            user_prof = UserProfile(
                user_id=demo_user.id,
                age=22,
                gender="FEMALE",
                budget_level="MEDIUM",
                location_city="Chennai",
                location_lat=Decimal("13.0827"),
                location_lng=Decimal("80.2707")
            )
            db.add(user_prof)

            # Skin Profile
            skin_prof = SkinProfile(
                user_id=demo_user.id,
                self_reported_skin_type="oily",
                sensitivity_level="MODERATE",
                primary_concerns="acne,excess_oil,enlarged_pores"
            )
            db.add(skin_prof)

            # Seed a baseline Skin Analysis
            analysis = SkinAnalysis(
                user_id=demo_user.id,
                image_file_path="uploads/demo_baseline.jpg",
                quality_score=Decimal("88.50"),
                detected_skin_type="oily",
                model_version="v1.0.0-classical-cv",
                is_follow_up=False,
                notes="Initial baseline dermatological CV assessment"
            )
            db.add(analysis)
            db.flush()

            features = [
                SkinFeature(skin_analysis_id=analysis.id, feature_name="hydration", feature_value=Decimal("0.4200"), confidence=Decimal("0.9000")),
                SkinFeature(skin_analysis_id=analysis.id, feature_name="oiliness", feature_value=Decimal("0.7800"), confidence=Decimal("0.9400")),
                SkinFeature(skin_analysis_id=analysis.id, feature_name="redness", feature_value=Decimal("0.3500"), confidence=Decimal("0.8800")),
                SkinFeature(skin_analysis_id=analysis.id, feature_name="pores", feature_value=Decimal("0.6500"), confidence=Decimal("0.9200")),
            ]
            db.add_all(features)

            # Environmental Context
            env = EnvironmentContext(
                user_id=demo_user.id,
                temperature=Decimal("31.5"),
                humidity=Decimal("72.0"),
                uv_index=Decimal("7.8"),
                weather_condition="Partly Cloudy"
            )
            db.add(env)

        db.commit()
        logger.info("Database seeding completed successfully.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error during seeding: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
    print("Database seeding completed successfully!")
