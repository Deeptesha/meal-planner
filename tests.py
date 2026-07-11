#!/usr/bin/env python3
"""
tests.py - Unit tests for budget logic, input sanitization, and caching
mechanisms in the meal planning micro-app.
"""

import json
import os
import sys
import unittest

# Ensure the parent directory is in python path to resolve local imports cleanly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import (
    InputSanitizer,
    LocalRecipeCache,
    MealPlannerService,
    InvalidInputError,
    BudgetTooLowError,
    run_app_interface
)


class TestBudgetCalculationLogic(unittest.TestCase):
    """Verifies that budget bounds, zero-values, and negative values are handled safely."""

    def test_valid_moderate_budget(self):
        """Test with a standard, valid budget."""
        payload = {"budget": 15.00, "exclusions": []}
        response_str = run_app_interface(payload)
        response = json.loads(response_str)
        
        self.assertNotIn("status", response)  # Indicates a successful generation, not error
        self.assertIn("day_plan", response)
        self.assertEqual(response["metadata"]["security_check_status"], "passed")
        self.assertEqual(response["budget_analysis"]["feasibility_status"], "high")

    def test_valid_low_budget_staples(self):
        """Test that a low but feasible budget falls back to staples."""
        payload = {"budget": 5.10, "exclusions": []}
        response_str = run_app_interface(payload)
        response = json.loads(response_str)
        
        self.assertNotIn("status", response)
        self.assertEqual(response["budget_analysis"]["feasibility_status"], "low")
        # Ensure substitutions are recommended
        self.assertTrue(len(response["budget_analysis"]["suggested_budget_substitutions"]) > 0)

    def test_negative_budget(self):
        """Test that negative budgets are rejected with an invalid input error."""
        # direct sanitization check
        with self.assertRaises(InvalidInputError):
            InputSanitizer.sanitize_budget(-10.00)
            
        with self.assertRaises(InvalidInputError):
            InputSanitizer.sanitize_budget("-$5.00")

        # interface integration check
        payload = {"budget": -5.00, "exclusions": []}
        response_str = run_app_interface(payload)
        response = json.loads(response_str)
        self.assertEqual(response["status"], "error")
        self.assertIn("Budget cannot be a negative value", response["message"])

    def test_zero_value_budget(self):
        """Test that zero budgets trigger nutritional constraint checks."""
        # Direct sanitizer level
        budget = InputSanitizer.sanitize_budget(0.0)
        self.assertEqual(budget, 0.0)

        # Service level
        cache = LocalRecipeCache()
        service = MealPlannerService(cache)
        with self.assertRaises(BudgetTooLowError):
            service.generate_meal_plan(0.0, [])

        # Interface level
        payload = {"budget": 0.0, "exclusions": []}
        response_str = run_app_interface(payload)
        response = json.loads(response_str)
        self.assertEqual(response["status"], "error")
        self.assertIn("Budget too low for nutritional requirements", response["message"])

    def test_impossible_budget_too_low(self):
        """Test budget of $1/day fails validation."""
        payload = {"budget": 1.00, "exclusions": []}
        response_str = run_app_interface(payload)
        response = json.loads(response_str)
        
        self.assertEqual(response["status"], "error")
        self.assertIn("Budget too low for nutritional requirements", response["message"])


class TestInputSanitization(unittest.TestCase):
    """Verifies input sanitization against whitelist and rejection of unsafe scripts/SQL injection."""

    def test_whitelist_valid_characters(self):
        """Text inputs containing letters, digits, dashes, and underscores should pass."""
        inputs = ["peanuts", "green-lentils", "soy_milk", "fish, wheat"]
        for val in inputs:
            sanitized = InputSanitizer.sanitize_text(val)
            self.assertEqual(sanitized, val)

    def test_whitelist_prohibited_characters(self):
        """Inputs containing script or SQL tokens should raise InvalidInputError."""
        malicious_inputs = [
            "<script>alert(1)</script>",
            "peanuts; DROP TABLE users;",
            "chicken' OR '1'='1",
            "lentils & rice",
            "beef#",
        ]
        for val in malicious_inputs:
            with self.assertRaises(InvalidInputError):
                InputSanitizer.sanitize_text(val)

    def test_exclusions_strictly_respected(self):
        """Confirm that excluded ingredients are not present in any meal or grocery list."""
        payload = {
            "budget": 15.00,
            "exclusions": ["salmon", "yogurt"]
        }
        response_str = run_app_interface(payload)
        response = json.loads(response_str)
        
        # Verify exclusions list
        self.assertNotIn("status", response)
        grocery_list = response["grocery_list"]
        for item in grocery_list:
            self.assertNotIn("salmon", item.lower())
            self.assertNotIn("yogurt", item.lower())


class TestLocalCachingMechanism(unittest.TestCase):
    """Ensures caching avoids duplicate processing and operates correctly."""

    def test_in_memory_cache_hit(self):
        """Verify memory cache returns same object without recalculating."""
        cache = LocalRecipeCache()
        service = MealPlannerService(cache)
        
        budget = 12.00
        exclusions = ["dairy"]
        
        # Generate and cache first run
        first_plan = service.generate_meal_plan(budget, exclusions)
        
        # Manually alter the cache to verify that subsequent reads hit the cache
        altered_breakfast = "Cached Meal Test"
        first_plan["day_plan"]["breakfast_meal_description"] = altered_breakfast
        cache.set(budget, exclusions, first_plan)
        
        # Retrieve second run
        second_plan = service.generate_meal_plan(budget, exclusions)
        self.assertEqual(
            second_plan["day_plan"]["breakfast_meal_description"], 
            altered_breakfast
        )


if __name__ == "__main__":
    unittest.main()
