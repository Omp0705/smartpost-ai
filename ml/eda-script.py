# Exploratory Data Analysis (EDA) script

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# 1. Load the Data
df = pd.read_csv("delivery_history_v5.csv")

print("--- 1. BASIC STATISTICS & SUMMARIES ---")
# Check for nulls (this will be 0 for your synthetic data)
print("\nMissing Values:\n", df.isnull().sum())

# Get mean, variance, percentiles for numerical columns (delays, etc.)
print("\nStatistical Summary:\n", df.describe())

# Check the distribution of text/categorical data
print("\nArea Distribution:\n", df['area'].value_counts())


print("\n--- 2. VISUALIZING DISTRIBUTIONS ---")
# Set the visual style for seaborn
sns.set_theme(style="whitegrid")
plt.figure(figsize=(15, 10))

# Plot A: Overall Success vs Failure rate
plt.subplot(2, 2, 1)
sns.countplot(data=df, x='success', palette='Set2')
plt.title('Overall Delivery Success (1) vs Failure (0)')

# Plot B: Distribution of Delay Minutes
plt.subplot(2, 2, 2)
sns.histplot(df['delay_minutes'], bins=30, kde=True, color='coral')
plt.title('Distribution of Delivery Delays (Minutes)')

# Plot C: Success Rate by Area
plt.subplot(2, 2, 3)
sns.barplot(data=df, x='area', y='success', errorbar=None, palette='viridis')
plt.title('Average Success Rate by Area')

# Plot D: Success Rate by Time Slot
plt.subplot(2, 2, 4)
sns.barplot(data=df, x='slot_id', y='success', errorbar=None, palette='magma')
plt.title('Average Success Rate by Time Slot')

plt.tight_layout()
plt.show()


print("\n--- 3. FEATURE RELATIONSHIPS & CORRELATIONS ---")
# To find mathematical correlations, we need to drop non-numeric columns like 'area' temporarily
numeric_df = df.drop(columns=['area', 'user_id'])

# Calculate the correlation matrix
corr_matrix = numeric_df.corr()


# Plot the Heatmap
plt.figure(figsize=(8, 6))
sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', vmin=-1, vmax=1, fmt=".2f")
plt.title("Correlation Heatmap (Numeric Features)")
plt.show()


print("\n--- 4. PAIR PLOTS (Multi-feature relationships) ---")
# A pairplot maps every feature against every other feature.
# We take a sample of 1000 rows so the graph doesn't take forever to render
sns.pairplot(df.sample(1000).drop(columns=['user_id']), hue='success', palette='husl')
plt.suptitle("Pairplot of Delivery Features", y=1.02)
plt.show()