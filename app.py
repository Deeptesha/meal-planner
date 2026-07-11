#!/usr/bin/env python3
"""
app.py - AI-powered meal planning micro-app.
Provides secure input sanitization, local recipe caching, budget feasibility 
analysis, and accessibility-friendly JSON output format.
"""

import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Dict, List, Optional, Tuple, Any


class MealPlannerError(Exception):
    """Base exception class for the Meal Planner application."""
    pass


class InvalidInputError(MealPlannerError):
    """Exception raised when user input is invalid or contains unsafe characters."""
    pass


class BudgetTooLowError(MealPlannerError):
    """Exception raised when the budget is too low to meet nutritional needs."""
    pass


class InputSanitizer:
    """Handles secure input validation and sanitization using a strict whitelist."""

    # Allowed characters: alphanumeric, spaces, dashes, underscores, and commas
    WHITELIST_PATTERN = re.compile(r"^[a-zA-Z0-9\s\-_,]*$")

    @classmethod
    def sanitize_text(cls, text: str, field_name: str = "Input") -> str:
        """
        Validates text input against a strict whitelist.
        Raises InvalidInputError if invalid characters are detected.
        """
        if not text:
            return ""
        
        # Strip leading/trailing whitespaces and check against whitelist
        cleaned = text.strip()
        if not cls.WHITELIST_PATTERN.match(cleaned):
            raise InvalidInputError(
                f"{field_name} contains prohibited characters. "
                "Only letters, numbers, spaces, commas, dashes, and underscores are allowed."
            )
        return cleaned

    @classmethod
    def sanitize_budget(cls, budget_input: Any) -> float:
        """
        Validates and parses budget inputs.
        Raises InvalidInputError for malformed values.
        """
        if budget_input is None:
            raise InvalidInputError("Budget is required.")

        try:
            # If it's a string, clean it up
            if isinstance(budget_input, str):
                cleaned = budget_input.strip().lstrip("$")
                budget = float(cleaned)
            elif isinstance(budget_input, (int, float)):
                budget = float(budget_input)
            else:
                raise ValueError()
        except ValueError:
            raise InvalidInputError("Budget must be a valid positive number.")

        if budget < 0:
            raise InvalidInputError("Budget cannot be a negative value.")
        
        return budget


class LocalRecipeCache:
    """
    Handles local recipe and meal plan caching to minimize processing overhead.
    Maintains memory-based cache by default to prevent unauthorized persistent storage.
    Can persist to a local file only if explicitly requested.
    """

    def __init__(self, persist_to_disk: bool = False, cache_file_path: str = ".recipe_cache.json"):
        self.persist_to_disk = persist_to_disk
        self.cache_file_path = cache_file_path
        self._cache: Dict[str, Dict[str, Any]] = {}

        if self.persist_to_disk:
            self._load_from_disk()

    def _generate_key(self, budget: float, exclusions: List[str]) -> str:
        """Generates a unique cache key based on sanitized sorted exclusions and budget tier."""
        # Categorize budget into tiers to maximize cache hit rates
        if budget < 3.0:
            tier = "too_low"
        elif budget < 7.0:
            tier = "low_budget"
        elif budget < 15.0:
            tier = "moderate_budget"
        else:
            tier = "high_budget"

        sorted_exclusions = ",".join(sorted([e.lower().strip() for e in exclusions if e.strip()]))
        return f"{tier}_excl:{sorted_exclusions}"

    def get(self, budget: float, exclusions: List[str]) -> Optional[Dict[str, Any]]:
        """Retrieves a cached meal plan if available."""
        key = self._generate_key(budget, exclusions)
        return self._cache.get(key)

    def set(self, budget: float, exclusions: List[str], plan: Dict[str, Any]) -> None:
        """Saves a meal plan to the cache."""
        key = self._generate_key(budget, exclusions)
        self._cache[key] = plan
        if self.persist_to_disk:
            self._save_to_disk()

    def clear(self) -> None:
        """Clears the cache."""
        self._cache.clear()
        if self.persist_to_disk:
            self._save_to_disk()

    def _load_from_disk(self) -> None:
        """Loads cache from disk (only called if persistence is explicitly enabled)."""
        try:
            with open(self.cache_file_path, "r", encoding="utf-8") as f:
                self._cache = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self._cache = {}

    def _save_to_disk(self) -> None:
        """Saves cache to disk (only called if persistence is explicitly enabled)."""
        try:
            with open(self.cache_file_path, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, indent=2)
        except OSError as e:
            # Silently handle disk write errors in micro-app environment or log them safely
            sys.stderr.write(f"Warning: Could not save cache to disk: {e}\n")


class MealPlannerService:
    """Core logic engine for meal plan generation, budget analysis, and substitutions."""

    # Nutrition-rich database of recipes categorised by cost and ingredients
    RECIPE_DATABASE = [
        {
            "meal_type": "breakfast",
            "name": "Oatmeal with Sliced Bananas, Chia Seeds, and Peanut Butter",
            "cost": 1.00,
            "ingredients": ["rolled oats", "bananas", "chia seeds", "peanut butter"],
            "staple": True
        },
        {
            "meal_type": "breakfast",
            "name": "Greek Yogurt with Honey and Granola",
            "cost": 2.00,
            "ingredients": ["greek yogurt", "honey", "granola"],
            "staple": False
        },
        {
            "meal_type": "lunch",
            "name": "Spiced Lentil Dal with Steamed Brown Rice and Garlic Spinach",
            "cost": 1.50,
            "ingredients": ["brown lentils", "brown rice", "garlic", "spinach", "olive oil"],
            "staple": True
        },
        {
            "meal_type": "lunch",
            "name": "Chickpea Salad Wrap with Tomatoes and Cucumber",
            "cost": 2.00,
            "ingredients": ["chickpeas", "whole wheat wrap", "tomatoes", "cucumber", "tahini"],
            "staple": True
        },
        {
            "meal_type": "dinner",
            "name": "Baked Lemon-Herb Tofu with Roasted Sweet Potatoes and Broccoli",
            "cost": 2.50,
            "ingredients": ["firm tofu", "lemon", "sweet potatoes", "broccoli", "olive oil"],
            "staple": True
        },
        {
            "meal_type": "dinner",
            "name": "Pan-Seared Salmon with Quinoa and Asparagus",
            "cost": 7.00,
            "ingredients": ["salmon fillet", "quinoa", "asparagus", "lemon", "butter"],
            "staple": False
        }
    ]

    # Predefined high-value, lower-cost substitutions for expensive items
    SUBSTITUTION_DIRECTORY = {
        "salmon fillet": {
            "substitute": "firm tofu or chickpeas",
            "reason": "Reduces cost significantly while retaining high protein and fiber profiles."
        },
        "greek yogurt": {
            "substitute": "soy yogurt or rolled oats",
            "reason": "Provides a cost-effective, plant-based alternative."
        },
        "asparagus": {
            "substitute": "steamed broccoli",
            "reason": "Staple green vegetable that is rich in vitamins and more budget-friendly."
        }
    }

    def __init__(self, cache: LocalRecipeCache):
        self.cache = cache

    def generate_meal_plan(
        self, budget: float, exclusions: List[str]
    ) -> Dict[str, Any]:
        """
        Generates a daily meal plan, grocery list, and budget feasibility analysis.
        Follows constraints on budget validation, exclusions, and substitutions.
        """
        # 1. Budget Constraint Validation
        if budget < 3.00:
            raise BudgetTooLowError(
                "Budget too low for nutritional requirements. Please increase budget or reduce meal frequency."
            )

        # 2. Check Cache
        cached_plan = self.cache.get(budget, exclusions)
        if cached_plan:
            return cached_plan

        # 3. Filter Recipe Database against excluded ingredients
        cleaned_exclusions = [e.lower().strip() for e in exclusions if e.strip()]
        
        # Smart clinical allergen expansion
        expanded_exclusions = []
        for excl in cleaned_exclusions:
            expanded_exclusions.append(excl)
            # If the exclusion is generic "nut(s)", expand to specific nut varieties
            if excl in ("nut", "nuts", "tree nut", "tree nuts", "allergic to nuts", "allergic to all nuts"):
                expanded_exclusions.extend([
                    "peanut", "walnut", "almond", "cashew", "hazelnut", 
                    "pecan", "pistachio", "macadamia", "nut"
                ])
            elif excl in ("dairy", "milk", "allergic to milk"):
                expanded_exclusions.extend([
                    "milk", "yogurt", "butter", "cheese", "cream", "dairy"
                ])
        cleaned_exclusions = list(set(expanded_exclusions))
        
        available_recipes = []
        for recipe in self.RECIPE_DATABASE:
            # Check if any recipe ingredient matches excluded list
            has_exclusion = False
            for ingredient in recipe["ingredients"]:
                for excl in cleaned_exclusions:
                    if excl in ingredient:
                        # Prevent false positives: "butter" exclusion should not block "peanut butter"
                        if excl == "butter" and "peanut butter" in ingredient:
                            continue
                        # Prevent false positives: "milk" exclusion should not block "almond milk"
                        if excl == "milk" and "almond milk" in ingredient:
                            continue
                        has_exclusion = True
                        break
                if has_exclusion:
                    break
            if not has_exclusion:
                available_recipes.append(recipe)

        # 4. Separate meals by type
        breakfasts = [r for r in available_recipes if r["meal_type"] == "breakfast"]
        lunches = [r for r in available_recipes if r["meal_type"] == "lunch"]
        dinners = [r for r in available_recipes if r["meal_type"] == "dinner"]

        # Ensure we have at least one valid meal for each type
        if not breakfasts or not lunches or not dinners:
            raise MealPlannerError(
                "Cannot generate a balanced meal plan with current ingredient exclusions."
            )

        # 5. Build Meal Plan (greedy selection trying premium options first)
        selected_breakfast = breakfasts[-1]
        selected_lunch = lunches[-1]
        selected_dinner = dinners[-1]
        
        # Calculate base cost
        estimated_cost = selected_breakfast["cost"] + selected_lunch["cost"] + selected_dinner["cost"]
        substitutions_made = []

        # If estimated cost exceeds budget, substitute premium ingredients with cheaper ones
        if estimated_cost > budget:
            # Fall back to low-cost staples
            selected_breakfast = [b for b in breakfasts if b["staple"]][0]
            selected_lunch = [l for l in lunches if l["staple"]][0]
            selected_dinner = [d for d in dinners if d["staple"]][0]
            
            # Recalculate cost
            estimated_cost = selected_breakfast["cost"] + selected_lunch["cost"] + selected_dinner["cost"]
            
            # Document substitutions
            substitutions_made.append({
                "original_expensive_ingredient": "Premium fresh salmon/seafood or premium dairy items",
                "cheaper_nutritious_alternative": "Plant-based staples (tofu, lentils, brown rice)",
                "substitution_reasoning": "Substituted with nutrient-dense staples to fit within the lower budget tier."
            })

            # Check if fallback cost still exceeds the budget
            if estimated_cost > budget:
                raise BudgetTooLowError(
                    "Budget too low for nutritional requirements. Please increase budget or reduce meal frequency."
                )

        # 6. Construct Grocery List
        groceries = set()
        for meal in [selected_breakfast, selected_lunch, selected_dinner]:
            groceries.update(meal["ingredients"])
        grocery_list = sorted(list(groceries))

        # 7. Formulate feasibility
        feasibility = "high"
        if budget - estimated_cost < 1.00:
            feasibility = "medium"
        if budget - estimated_cost < 0.20:
            feasibility = "low"

        # 8. Create Accessible Output (verbose/clear keys for screen readers)
        output_plan = {
            "day_plan": {
                "breakfast_meal_description": selected_breakfast["name"],
                "lunch_meal_description": selected_lunch["name"],
                "dinner_meal_description": selected_dinner["name"]
            },
            "grocery_list": grocery_list,
            "budget_analysis": {
                "estimated_cost_in_dollars": round(estimated_cost, 2),
                "feasibility_status": feasibility,
                "suggested_budget_substitutions": substitutions_made
            },
            "metadata": {
                "security_check_status": "passed",
                "logic_version": "1.0"
            }
        }

        # Cache the result
        self.cache.set(budget, exclusions, output_plan)
        return output_plan


def run_app_interface(input_data: Dict[str, Any], persist_cache: bool = False) -> str:
    """
    Main execution wrapper designed to receive input safely, perform validation, 
    and format JSON outputs. Handles errors robustly.
    """
    cache = LocalRecipeCache(persist_to_disk=persist_cache)
    service = MealPlannerService(cache=cache)

    try:
        # Sanitize and validate inputs
        raw_budget = input_data.get("budget")
        raw_exclusions = input_data.get("exclusions", [])

        # Validate budget type and bounds
        budget = InputSanitizer.sanitize_budget(raw_budget)

        # Sanitize ingredients to avoid
        exclusions = []
        if isinstance(raw_exclusions, list):
            for item in raw_exclusions:
                if not isinstance(item, str):
                    raise InvalidInputError("Exclusions must be text values.")
                exclusions.append(InputSanitizer.sanitize_text(item, "Exclusion Item"))
        elif isinstance(raw_exclusions, str):
            # If comma separated
            exclusions = [
                InputSanitizer.sanitize_text(x, "Exclusion Item") 
                for x in raw_exclusions.split(",")
            ]
        else:
            raise InvalidInputError("Exclusions must be a list or comma-separated string.")

        # Generate meal plan
        meal_plan = service.generate_meal_plan(budget, exclusions)
        return json.dumps(meal_plan, indent=2)

    except (InvalidInputError, BudgetTooLowError) as e:
        # Expected error formatting per negative scenario rules
        error_response = {
            "status": "error",
            "message": str(e)
        }
        return json.dumps(error_response, indent=2)
    except Exception as e:
        # Catch-all safe error handling
        error_response = {
            "status": "error",
            "message": f"An unexpected system error occurred. Details: {str(e)}"
        }
        return json.dumps(error_response, indent=2)


class MealPlannerHTTPHandler(BaseHTTPRequestHandler):
    """
    HTTP Handler to serve static frontend dashboard assets and process
    meal plan requests via POST /api/generate_plan.
    """

    def do_GET(self):
        # Prevent Path Traversal by serving explicitly whitelisted static files
        if self.path == "/" or self.path == "/index.html":
            self.serve_static_file("index.html", "text/html")
        elif self.path == "/styles.css":
            self.serve_static_file("styles.css", "text/css")
        elif self.path == "/script.js":
            self.serve_static_file("script.js", "application/javascript")
        elif self.path == "/assets/blueberry_yogurt.jpg":
            self.serve_static_file("assets/blueberry_yogurt.jpg", "image/jpeg")
        elif self.path == "/assets/chickpea_bowl.jpg":
            self.serve_static_file("assets/chickpea_bowl.jpg", "image/jpeg")
        elif self.path == "/assets/salmon_plate.jpg":
            self.serve_static_file("assets/salmon_plate.jpg", "image/jpeg")
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def serve_static_file(self, filename: str, content_type: str):
        # Resolve path relative to app.py directory
        current_dir = os.path.dirname(os.path.abspath(__file__))
        static_dir = os.path.join(current_dir, "static")
        filepath = os.path.abspath(os.path.join(static_dir, filename))

        # Enforce file boundary constraints
        if not filepath.startswith(static_dir):
            self.send_response(403)
            self.end_headers()
            self.wfile.write(b"403 Forbidden")
            return

        try:
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except OSError:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 File Not Found")

    def do_POST(self):
        if self.path == "/api/generate_plan":
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)

            try:
                # Sanitize JSON parsing
                input_data = json.loads(post_data.decode('utf-8'))
            except json.JSONDecodeError:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(
                    json.dumps({"status": "error", "message": "Invalid JSON payload"}).encode('utf-8')
                )
                return

            # Execute clean logic interface
            response_json_str = run_app_interface(input_data)

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(response_json_str.encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")


def run_web_server(port: int = 8000):
    """Starts the static and API web server on the specified port."""
    server_address = ('', port)
    httpd = HTTPServer(server_address, MealPlannerHTTPHandler)
    print(f"Server successfully started. Open browser at http://localhost:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        httpd.server_close()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--server":
        # Cloud Run compatibility: check PORT env var, then fallback to 8080
        env_port = os.environ.get("PORT")
        port_num = int(env_port) if env_port else 8080
        if len(sys.argv) > 2:
            try:
                port_num = int(sys.argv[2])
            except ValueError:
                pass
        run_web_server(port_num)
    else:
        # Default fallback to CLI tool
        print("AI-Powered Meal Planning Micro-App (CLI Mode)")
        print("To run in GUI Server Mode, execute: python3 app.py --server")
        print("---------------------------------------------------------")
        print("Enter daily budget (e.g. 15.00):")
        try:
            user_budget = input("> ")
            print("Enter ingredients to avoid (comma-separated, e.g. peanuts, salmon):")
            user_excl = input("> ")
            
            exclusions_list = [x.strip() for x in user_excl.split(",") if x.strip()]
            
            input_payload = {
                "budget": user_budget,
                "exclusions": exclusions_list
            }
            
            result_json = run_app_interface(input_payload)
            print("\nGenerated Output:")
            print(result_json)
        except KeyboardInterrupt:
            print("\nProcess interrupted.")
            sys.exit(0)
