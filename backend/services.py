from find_67 import Find_67

# Initialize the AI Model (Singleton)
# We do this here so it can be imported by any router that needs it.
scanner = Find_67(use_gpu=False)