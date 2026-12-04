# Data provenance and limitations

Source: https://huggingface.co/datasets/mecha2019/fashion-product-images-small  
Original cited dataset: https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-small

The 24 clothing product names, source IDs, colours, categories, seasons and use labels are represented as **public catalog metadata**, manually transcribed from the dataset viewer. The original source value `Fall` was mapped to `Autumn` for the application's allowed season values. Prices and image path links are NULL because these could not be reliably verified from the excerpt. The GitHub `demo_images/` files are not validated mappings to the chosen source IDs.

The demo USER / OUTFIT / OUTFIT_ITEM / WEAR_HISTORY rows, and assignments of products to demo users, are **synthetic test fixtures**, not real-world evidence of private wardrobes or actual wear history. Reports and screenshots must identify them as demo data. Never claim all data are actual real user transactions. If the lecturer requires strictly observed user records, replace the synthetic records with consented observations and document their provenance.

This data is provided for class demonstration and schema tests, not for making claims about real consumer behavior.
