/* script.js - Dynamic Interface Logic for NutriPlan CLI/Web */

// Global State
const appState = {
  budget: 15.50,
  exclusions: []
};

// DOM Elements
const elements = {
  mealCardsContainer: document.getElementById('meal-cards-container'),
  groceryChecklist: document.getElementById('grocery-checklist'),
  budgetAmountDisplay: document.getElementById('budget-amount-display'),
  feasibilityBadge: document.getElementById('feasibility-badge'),
  optimizationSubstitutionsList: document.getElementById('optimization-substitutions-list'),
  modificationInput: document.getElementById('modification-input'),
  btnModificationSend: document.getElementById('btn-modification-send'),
  btnNewPlan: document.getElementById('btn-new-plan'),
  searchInput: document.getElementById('search-input'),
  securityStatusText: document.getElementById('security-status-text'),
  securityBadgeDot: document.getElementById('security-badge-dot'),
  footerLogicVersion: document.getElementById('footer-logic-version')
};

// Initialize Application
document.addEventListener('DOMContentLoaded', () => {
  setupChecklistListeners();
  setupActionListeners();
  fetchMealPlan();
});

// Setup listeners for checking/unchecking grocery list items
function setupChecklistListeners() {
  if (!elements.groceryChecklist) return;

  elements.groceryChecklist.addEventListener('change', (event) => {
    if (event.target.classList.contains('checklist-checkbox')) {
      const itemRow = event.target.closest('.checklist-item');
      if (event.target.checked) {
        itemRow.classList.add('checked-item');
      } else {
        itemRow.classList.remove('checked-item');
      }
    }
  });
}

// Setup core click/input action listeners
function setupActionListeners() {
  // Modification input send button
  if (elements.btnModificationSend && elements.modificationInput) {
    elements.btnModificationSend.addEventListener('click', handleQuickModification);
    elements.modificationInput.addEventListener('keypress', (e) => {
      if (e.key === 'Enter') handleQuickModification();
    });
  }

  // "+ New Plan" Button
  if (elements.btnNewPlan) {
    elements.btnNewPlan.addEventListener('click', () => {
      const newBudgetStr = prompt("Enter a daily budget in dollars (e.g. 12.00):", appState.budget.toFixed(2));
      if (newBudgetStr === null) return; // cancelled
      
      const newExclStr = prompt("Enter ingredients to avoid (comma-separated, e.g. peanuts, dairy):", appState.exclusions.join(", "));
      if (newExclStr === null) return; // cancelled
      
      // Parse budget
      const parsedBudget = parseFloat(newBudgetStr.replace('$', '').trim());
      if (isNaN(parsedBudget) || parsedBudget <= 0) {
        alert("Please enter a valid positive number for the budget.");
        return;
      }
      
      // Parse exclusions
      const parsedExclusions = newExclStr.split(',')
        .map(x => x.trim())
        .filter(x => x.length > 0);

      appState.budget = parsedBudget;
      appState.exclusions = parsedExclusions;
      fetchMealPlan();
    });
  }

  // Search input simulation
  if (elements.searchInput) {
    elements.searchInput.addEventListener('input', (e) => {
      const query = e.target.value.toLowerCase().trim();
      const cards = document.querySelectorAll('.meal-card');
      
      cards.forEach(card => {
        const title = card.querySelector('.meal-title').textContent.toLowerCase();
        const desc = card.querySelector('.meal-description').textContent.toLowerCase();
        if (title.includes(query) || desc.includes(query)) {
          card.style.display = 'flex';
        } else {
          card.style.display = 'none';
        }
      });
    });
  }
}

// Parse modifications from the quick modification panel
function handleQuickModification() {
  const text = elements.modificationInput.value.trim();
  if (!text) return;

  // Clear input
  elements.modificationInput.value = '';

  // Regex checks for commands
  // Match "Exclude peanuts" or "Exclude salmon, beef"
  const excludeMatch = text.match(/^(?:exclude|avoid|remove)\s+(.+)$/i);
  // Match "Budget 12.00" or "Set budget to 12.00"
  const budgetMatch = text.match(/^(?:budget|set budget to)\s+\$?(?:\d+(?:\.\d+)?)$/i);
  const budgetValMatch = text.match(/\d+(?:\.\d+)?/);

  if (excludeMatch) {
    const items = excludeMatch[1].split(',').map(x => x.trim()).filter(x => x);
    appState.exclusions = [...new Set([...appState.exclusions, ...items])];
    showToastNotification(`Added exclusions: ${items.join(', ')}`);
    fetchMealPlan();
  } else if (budgetMatch && budgetValMatch) {
    const newBudget = parseFloat(budgetValMatch[0]);
    if (newBudget > 0) {
      appState.budget = newBudget;
      showToastNotification(`Set daily budget to $${newBudget.toFixed(2)}`);
      fetchMealPlan();
    } else {
      showToastNotification("Invalid budget value.", true);
    }
  } else {
    // If it is just a list of items to exclude, assume exclusion
    const items = text.split(',').map(x => x.trim()).filter(x => x);
    if (items.length > 0) {
      appState.exclusions = [...new Set([...appState.exclusions, ...items])];
      showToastNotification(`Excluding: ${items.join(', ')}`);
      fetchMealPlan();
    } else {
      showToastNotification("Command not recognized. Try 'Exclude peanuts' or 'Budget 12.00'.", true);
    }
  }
}

// Fetch meal plan data from server API
async function fetchMealPlan() {
  try {
    const response = await fetch('/api/generate_plan', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        budget: appState.budget,
        exclusions: appState.exclusions
      })
    });

    const data = await response.json();
    
    if (data.status === 'error') {
      handleErrorResponse(data.message);
      return;
    }

    renderMealPlan(data);

  } catch (error) {
    handleErrorResponse("Could not connect to the meal planning server API.");
    console.error("Fetch error:", error);
  }
}

// Render retrieved meal plan to DOM
function renderMealPlan(data) {
  // 1. Update Meal Cards
  const mealKeys = ['breakfast', 'lunch', 'dinner'];
  const mealTimes = {
    'breakfast': { time: 'BREAKFAST • 08:00 AM', image: 'assets/blueberry_yogurt.jpg' },
    'lunch': { time: 'LUNCH • 01:30 PM', image: 'assets/chickpea_bowl.jpg' },
    'dinner': { time: 'DINNER • 07:00 PM', image: 'assets/salmon_plate.jpg' }
  };

  elements.mealCardsContainer.innerHTML = '';
  
  // Extract meals from the returned schema
  const plan = data.day_plan;
  const breakfastText = plan.breakfast_meal_description || plan.breakfast;
  const lunchText = plan.lunch_meal_description || plan.lunch;
  const dinnerText = plan.dinner_meal_description || plan.dinner;

  const meals = {
    'breakfast': { name: breakfastText, desc: getMockMealDesc(breakfastText), nutrients: getMockNutrients('breakfast', breakfastText) },
    'lunch': { name: lunchText, desc: getMockMealDesc(lunchText), nutrients: getMockNutrients('lunch', lunchText) },
    'dinner': { name: dinnerText, desc: getMockMealDesc(dinnerText), nutrients: getMockNutrients('dinner', dinnerText) }
  };

  mealKeys.forEach(key => {
    const meal = meals[key];
    const timeInfo = mealTimes[key];

    const card = document.createElement('article');
    card.className = 'meal-card';
    card.setAttribute('aria-labelledby', `${key}-title`);
    
    card.innerHTML = `
      <div class="meal-card-image-wrapper">
        <img src="${timeInfo.image}" alt="${meal.name}" class="meal-card-image">
      </div>
      <div class="meal-card-body">
        <div class="meal-card-header">
          <span class="meal-time">${timeInfo.time}</span>
          <button class="btn-more-options" aria-label="More options for ${key}">•••</button>
        </div>
        <h4 class="meal-title" id="${key}-title">${meal.name}</h4>
        <p class="meal-description">${meal.desc}</p>
        <div class="meal-nutrients">
          ${meal.nutrients.map(nut => `<span class="nutrient-badge"><strong>${nut.label}</strong> ${nut.value}</span>`).join('')}
        </div>
      </div>
    `;
    elements.mealCardsContainer.appendChild(card);
  });

  // 2. Update Grocery List
  elements.groceryChecklist.innerHTML = '';
  data.grocery_list.forEach((item, index) => {
    const itemId = `item-${index}`;
    const div = document.createElement('div');
    div.className = 'checklist-item';
    
    // Simulating that 1lb brown lentils might be checked off if it was selected
    const isChecked = item.toLowerCase().includes('lentil') ? 'checked' : '';
    if (isChecked) {
      div.classList.add('checked-item');
    }

    div.innerHTML = `
      <input type="checkbox" id="${itemId}" class="checklist-checkbox" ${isChecked}>
      <label for="${itemId}">${capitalizeFirstLetter(item)}</label>
    `;
    elements.groceryChecklist.appendChild(div);
  });

  // 3. Update Budget Analysis
  const cost = data.budget_analysis.estimated_cost_in_dollars || data.budget_analysis.estimated_cost;
  elements.budgetAmountDisplay.textContent = `$${cost.toFixed(2)}`;
  
  const feasibility = data.budget_analysis.feasibility_status || data.budget_analysis.feasibility;
  elements.feasibilityBadge.textContent = `${feasibility.toUpperCase()} FEASIBILITY`;
  
  // Set badge classes
  elements.feasibilityBadge.className = 'badge badge-feasibility';
  if (feasibility.toLowerCase() === 'high') {
    elements.feasibilityBadge.classList.add('badge-high');
  } else if (feasibility.toLowerCase() === 'medium') {
    elements.feasibilityBadge.classList.add('badge-medium');
  } else {
    elements.feasibilityBadge.classList.add('badge-low');
  }

  // 4. Update Substitutions List
  elements.optimizationSubstitutionsList.innerHTML = '';
  const substitutions = data.budget_analysis.suggested_budget_substitutions || data.budget_analysis.substitutions || [];
  
  if (substitutions.length === 0) {
    // Show standard baseline optimization substitutions if no active substitutions were forced
    elements.optimizationSubstitutionsList.innerHTML = `
      <li>
        <span class="opt-desc">Staple baseline alignment</span>
        <span class="opt-diff">Optimized</span>
      </li>
    `;
  } else {
    substitutions.forEach(sub => {
      const orig = sub.original_expensive_ingredient || sub.original_ingredient;
      const alt = sub.cheaper_nutritious_alternative || sub.substitute;
      elements.optimizationSubstitutionsList.innerHTML += `
        <li>
          <span class="opt-desc">${capitalizeFirstLetter(alt)} instead of ${capitalizeFirstLetter(orig)}</span>
          <span class="opt-diff">Saved</span>
        </li>
      `;
    });
  }

  // 5. Update Footer Meta
  elements.securityStatusText.textContent = `SECURITY CHECK: ${data.metadata.security_check_status.toUpperCase()}`;
  elements.footerLogicVersion.textContent = `Logic Version: ${data.metadata.logic_version}-clinical`;
}

// Display error scenarios nicely inside the UI instead of alerts
function handleErrorResponse(errorMessage) {
  // Show in-app warning banner or alert dialog box
  alert(`Warning: ${errorMessage}`);
  
  // Reset elements to reflect invalid state
  elements.budgetAmountDisplay.textContent = "--";
  elements.feasibilityBadge.textContent = "INVALID CONFIG";
  elements.feasibilityBadge.className = 'badge badge-feasibility badge-low';
}

// Show a transient toast message on input change/commands
function showToastNotification(message, isError = false) {
  // Simple toast logging or console feedback
  console.log(`[Toast] ${message}`);
}

// Helper: capitalize string first letter
function capitalizeFirstLetter(string) {
  return string.charAt(0).toUpperCase() + string.slice(1);
}

// Helper: Mock description matching for recipe lists to match UI
function getMockMealDesc(mealName) {
  const nameLower = mealName.toLowerCase();
  if (nameLower.includes('blueberry')) {
    return "Non-fat Greek yogurt, fresh blueberries, organic chia seeds, crushed walnuts.";
  }
  if (nameLower.includes('chickpea')) {
    return "Quinoa base, spiced chickpeas, cucumbers, lemon-tahini dressing, parsley.";
  }
  if (nameLower.includes('salmon')) {
    return "Sustainably caught salmon, braised brown lentils, wilted baby spinach, lemon zest.";
  }
  if (nameLower.includes('tofu')) {
    return "Firm tofu cubes marinated in lemon herb dressing, roasted sweet potato wedges, steamed broccoli.";
  }
  if (nameLower.includes('dal')) {
    return "Rich spiced brown lentils served with steamed organic brown rice and a side of sautéed garlic spinach.";
  }
  return "Healthy nutrition-dense diet plan curated by Dr. Sarah Chen.";
}

// Helper: Mock nutrient values to match UI design metrics
function getMockNutrients(mealType, mealName) {
  const nameLower = mealName.toLowerCase();
  if (mealType === 'breakfast') {
    if (nameLower.includes('blueberry')) {
      return [{ label: 'CALORIES', value: '320 kcal' }, { label: 'PROTEIN', value: '24g' }, { label: 'CARBS', value: '18g' }];
    }
    return [{ label: 'CALORIES', value: '250 kcal' }, { label: 'PROTEIN', value: '15g' }, { label: 'CARBS', value: '20g' }];
  }
  if (mealType === 'lunch') {
    if (nameLower.includes('chickpea')) {
      return [{ label: 'CALORIES', value: '540 kcal' }, { label: 'PROTEIN', value: '18g' }, { label: 'FIBER', value: '12g' }];
    }
    return [{ label: 'CALORIES', value: '450 kcal' }, { label: 'PROTEIN', value: '16g' }, { label: 'CARBS', value: '45g' }];
  }
  if (mealType === 'dinner') {
    if (nameLower.includes('salmon')) {
      return [{ label: 'CALORIES', value: '480 kcal' }, { label: 'OMEGA-3', value: 'High' }, { label: 'PROTEIN', value: '32g' }];
    }
    return [{ label: 'CALORIES', value: '380 kcal' }, { label: 'PROTEIN', value: '22g' }, { label: 'FIBER', value: '10g' }];
  }
  return [];
}
