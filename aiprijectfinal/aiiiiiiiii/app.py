from flask import Flask, render_template, request, jsonify
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score
import hashlib  # For generating unique file hashes
import openpyxl

# Initialize Flask app
app = Flask(__name__)

# Cache for file-based predictions
file_cache = {}

# Define loan eligibility threshold
CREDIT_SCORE_THRESHOLD = 500

# Load and preprocess historical data (`bank.xlsx`)
try:
    historical_data = pd.read_excel("bank.xlsx", engine="openpyxl")
    historical_data.columns = historical_data.columns.str.strip()  # Clean column names
    historical_data["WITHDRAWAL AMT"] = historical_data["WITHDRAWAL AMT"].fillna(0)
    historical_data["DEPOSIT AMT"] = historical_data["DEPOSIT AMT"].fillna(0)
    historical_data["BALANCE AMT"] = historical_data["BALANCE AMT"].fillna(0)

    # Convert to numeric
    historical_data["WITHDRAWAL AMT"] = pd.to_numeric(historical_data["WITHDRAWAL AMT"], errors="coerce")
    historical_data["DEPOSIT AMT"] = pd.to_numeric(historical_data["DEPOSIT AMT"], errors="coerce")
    historical_data["BALANCE AMT"] = pd.to_numeric(historical_data["BALANCE AMT"], errors="coerce")

    # Define features and target
    X_historical = historical_data[["WITHDRAWAL AMT", "DEPOSIT AMT", "BALANCE AMT"]]
    y_historical = np.clip(historical_data["BALANCE AMT"] * 0.01 + 500, 300, 850)

    # Train the model
    rf_model = RandomForestRegressor(n_estimators=50, max_depth=10, random_state=42)
    rf_model.fit(X_historical, y_historical)
except Exception as e:
    print(f"Error loading historical data: {e}")
    rf_model = None



@app.route('/')
def home():
    return render_template('index.html')

@app.route('/predict', methods=['POST'])
def predict():
    try:
        # Get input data from the form
        user_name = request.form.get("name", "Unknown")
        loan_amount = float(request.form.get("loan_amount", 0))
        bank_statement = request.files.get('bank_statement')

        if not bank_statement:
            return jsonify({"error": "Bank statement file is required"})

        # Generate a unique hash for the file to detect duplicates
        file_hash = hashlib.md5(bank_statement.read()).hexdigest()
        bank_statement.seek(0)  # Reset file pointer for reading later

        # Check cache for previous results
        if file_hash in file_cache:
            result = file_cache[file_hash]
            result["cached"] = True  # Indicate cached result
            return render_template('index.html', result=result)

        # Determine file type and process accordingly
        file_extension = bank_statement.filename.split('.')[-1].lower()
        try:
            if file_extension == 'csv':
                statement_df = pd.read_csv(bank_statement)
            elif file_extension in ['xls', 'xlsx']:
                statement_df = pd.read_excel(bank_statement, engine='openpyxl')
            else:
                return jsonify({"error": "Unsupported file format. Please upload a CSV or XLSX file."})
        except Exception as e:
            return jsonify({"error": f"Failed to read the file. Please ensure it is a valid {file_extension.upper()} file. Error: {str(e)}"})

        # Clean and prepare the user data
        statement_df.columns = statement_df.columns.str.strip()
        statement_df["WITHDRAWAL AMT"] = statement_df["WITHDRAWAL AMT"].fillna(0)
        statement_df["DEPOSIT AMT"] = statement_df["DEPOSIT AMT"].fillna(0)
        statement_df["BALANCE AMT"] = statement_df["BALANCE AMT"].fillna(0)

        statement_df["WITHDRAWAL AMT"] = pd.to_numeric(statement_df["WITHDRAWAL AMT"], errors="coerce")
        statement_df["DEPOSIT AMT"] = pd.to_numeric(statement_df["DEPOSIT AMT"], errors="coerce")
        statement_df["BALANCE AMT"] = pd.to_numeric(statement_df["BALANCE AMT"], errors="coerce")

        # Calculate average balance for prediction
        average_balance = statement_df["BALANCE AMT"].mean() if not statement_df.empty else 0
        input_features = pd.DataFrame([{
            "WITHDRAWAL AMT": 0,
            "DEPOSIT AMT": 0,
            "BALANCE AMT": average_balance
        }])

        # Predict the credit score using the pretrained model
        if rf_model is None:
            return jsonify({"error": "The model is not properly initialized."})

        predicted_score = rf_model.predict(input_features)[0]

        # Determine loan eligibility
        loan_status = "Applicable" if predicted_score > CREDIT_SCORE_THRESHOLD else "Not Applicable"

        # Cache the result
        result = {
            "User Name": user_name,
            "Loan Amount": loan_amount,
            "Average Balance": round(average_balance, 2),
            "Predicted Credit Score": round(predicted_score, 2),
            "Loan Eligibility": loan_status
        }
        file_cache[file_hash] = result

        return render_template('index.html', result=result)
    except Exception as e:
        return render_template('index.html', error=str(e))

if __name__ == '__main__':
    app.run(debug=True)

