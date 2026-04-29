from sklearn.model_selection import GridSearchCV
import numpy as np

print("⚙️ Initiating Advanced Model Optimization...")

# 1. Calculate the exact class imbalance ratio for scale_pos_weight
# Ratio = Count of Failures (0) / Count of Successes (1)
failures_count = len(y_train[y_train == 0])
success_count = len(y_train[y_train == 1])
imbalance_ratio = failures_count / success_count

# 2. Define the exact grid of parameters to test
param_grid = {
    'max_depth': [4, 6, 8],
    'learning_rate': [0.01, 0.05, 0.1],
    'n_estimators': [200, 300, 400]
}

# 3. Initialize the base model with the imbalance ratio
base_model = xgb.XGBClassifier(
    objective="binary:logistic",
    scale_pos_weight=imbalance_ratio,
    random_state=42
)

# 4. Run GridSearchCV with 5-Fold Cross Validation
print("🔍 Running Grid Search (This might take a minute or two)...")
grid_search = GridSearchCV(
    estimator=base_model, 
    param_grid=param_grid, 
    scoring='roc_auc', # We tell it to optimize for AUC, not just Accuracy
    cv=5,              # 5-Fold Cross Validation
    verbose=1,
    n_jobs=-1          # Uses all your CPU cores to train faster
)

# Train all combinations and find the best one
grid_search.fit(X_train_clean, y_train)

# Extract the absolute best model
model = grid_search.best_estimator_

print("\n🏆 Optimization Complete!")
print(f"Best Parameters Found: {grid_search.best_params_}")

# Now you evaluate this optimized model on your X_test_clean exactly like before