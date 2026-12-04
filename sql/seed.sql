-- SOURCE / HONESTY NOTICE: Fashion product names, colours, seasons and product IDs
-- are transcribed from the public dataset viewer referenced in data provenance CSV.
-- All accounts, who-owns-which-item associations, outfits, and wear logs below are
-- transparently SYNTHETIC DEMO FIXTURES, NOT real wardrobes or observed wearing events.
-- Prices are NULL because the source preview has no verified price field.
-- Images are NULL because no trustworthy local downloaded-to-source mapping exists.
-- DO NOT represent the demo activity as real-world behavior in reports.
USE amoire;

INSERT INTO category (category_id,name,kind) VALUES
(1,'Shirts','Topwear'),
(2,'Sweatshirts','Topwear'),
(3,'Formal Shoes','Shoes'),
(4,'Tshirts','Topwear'),
(5,'Handbags','Bags'),
(6,'Casual Shoes','Shoes'),
(7,'Flats','Shoes'),
(8,'Kurtas','Topwear'),
(9,'Waistcoat','Topwear'),
(10,'Shorts','Bottomwear'),
(11,'Tops','Topwear'),
(12,'Dresses','Dress'),
(13,'Scarves','Scarves'),
(14,'Sports Shoes','Shoes');

INSERT INTO `user` (user_id,public_id,username,email,password_hash) VALUES
(1,'e5391fec-15d3-4797-ac70-74fdffee7fce','demo_user_1','demo1@example.com','$argon2id$v=19$m=65536,t=3,p=4$l1H8yzBDRZuoNlW0hQnBXA$WTLMUNweOW7tP8JhIqfPPDIDInUbkFh8YMqhYTEvV40'),
(2,'bb49d918-40f6-4a1c-8fbc-b4a6ae133ac8','demo_user_2','demo2@example.com','$argon2id$v=19$m=65536,t=3,p=4$G0/48yuLagV66Pa7nNomGQ$g+rzzZEXTEnxQxai8iOvHSpK2l/N+bOioX1v0bBqJKs'),
(3,'6a57d590-f796-440f-81a8-f277c7f8c62f','demo_user_3','demo3@example.com','$argon2id$v=19$m=65536,t=3,p=4$Ykz3bzsUwe6JWsMWbQm6DQ$/iy6op/Yp0kTNMxE29cuU+q8yvnh7hgIw9MN3Pmwp7Y');

INSERT INTO clothing_item (item_id,public_id,user_id,category_id,name,colour,season,style,tags,image_path,price,source_product_id,source_dataset_url) VALUES
(1,'5657e822-fb71-4ae6-a88c-4f5958818e74',1,1,'Reid & Taylor Men Check Purple Shirts','Purple','Autumn','Formal',NULL,NULL,NULL,12369,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(2,'7498ec76-1542-4abf-8581-2ad854d64807',1,2,'ADIDAS Men Lfc Auth Hood Grey Sweatshirts','Grey','Autumn','Sports',NULL,NULL,NULL,13089,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(3,'bdfdd39e-21c2-46a0-b5a4-c7b2b782a260',1,3,'Buckaroo Men Flores Black Formal Shoes','Black','Winter','Formal',NULL,NULL,NULL,9036,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(4,'15143f7f-0937-452b-990b-526c5d522c37',1,4,'Fila Men''s Round Neck Navy Blue T-shirt','Navy Blue','Autumn','Sports',NULL,NULL,NULL,7990,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(5,'1164bcb1-baff-4a36-95e1-4371ec066009',1,5,'Murcia Women Casual Brown Handbag','Brown','Winter','Casual',NULL,NULL,NULL,21977,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(6,'1820e6f2-0b5b-4f4f-a8c9-4364607b003d',1,1,'John Players Men Navy Blue Shirt','Navy Blue','Summer','Formal',NULL,NULL,NULL,37812,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(7,'cd5dde60-081f-47bd-b356-4b223babdd09',1,1,'John Players Men Brown Shirt','Brown','Summer','Casual',NULL,NULL,NULL,56825,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(8,'712dd323-257c-44af-87fd-da54b81e233d',1,6,'Gas Men Europa White Shoes','White','Winter','Casual',NULL,NULL,NULL,39988,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(9,'dbc6d65b-a74b-4508-a00e-13f03ed1b290',2,7,'Carlton London Women Black & Gold Toned Flats','Black','Winter','Casual',NULL,NULL,NULL,59051,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(10,'7091bd22-0cc4-4cc3-ad6e-302e22b9112d',2,8,'Diva Women Embroided Green Kurta','Green','Autumn','Ethnic',NULL,NULL,NULL,20099,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(11,'afc2ed1f-d255-4bac-88e7-30079427a6a2',2,5,'Rocky S Women White Handbag','White','Summer','Casual',NULL,NULL,NULL,58183,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(12,'afa969db-a475-49a9-b719-9bee402311e0',2,6,'Vans Men Classic Slip-On Purple & Black Shoes','Purple','Summer','Casual',NULL,NULL,NULL,29570,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(13,'95ec0d68-d706-4cd5-8cd6-aade0bcf9826',2,4,'Jealous 21 Women''s Pink T-shirt','Pink','Summer','Casual',NULL,NULL,NULL,3954,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(14,'54aa7e80-dadb-434b-8d40-d115069e1da7',2,7,'Catwalk Women Leather Brown Flats','Brown','Winter','Casual',NULL,NULL,NULL,2886,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(15,'91b03913-26cf-44d1-9159-4a1001f7bf3c',2,9,'Scullers Men Grey Waistcoat','Grey','Autumn','Casual',NULL,NULL,NULL,8580,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(16,'05842d5b-3231-40ae-954d-7c51d9a5e775',2,10,'Puma Men Long Logo Black Bermuda','Black','Summer','Sports',NULL,NULL,NULL,18005,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(17,'502bcb5f-977a-41ba-9b09-998073ae9c56',3,10,'Do U Speak Green Men Blue Shorts','Blue','Summer','Casual',NULL,NULL,NULL,54924,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(18,'898b901e-7bc0-47f0-abd2-9f1987535bd2',3,11,'Mineral Women Green Top','Green','Summer','Casual',NULL,NULL,NULL,49653,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(19,'6b9f4ed5-797a-4bb8-bc2f-9666232e76c8',3,12,'Arrow Woman Women Blue Dress','Blue','Summer','Casual',NULL,NULL,NULL,39716,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(20,'21bb9545-c5a0-436a-9e9e-7628c5ecef37',3,13,'Femella Women Brown Scarf','Brown','Summer','Casual',NULL,NULL,NULL,25947,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(21,'227e0d4a-ddfb-4823-9bc9-6f5fa0369b87',3,14,'ADIDAS Men''s Lowell White Silver Shoe','White','Summer','Sports',NULL,NULL,NULL,6628,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(22,'603af362-6674-4621-895e-03077440655f',3,2,'ADIDAS Men Blue Sweatshirt','Blue','Autumn','Casual',NULL,NULL,NULL,23876,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(23,'23ccb73a-7b5c-4e94-a33b-f5f2bacd0781',3,4,'Nike Women Black T-shirt','Black','Autumn','Sports',NULL,NULL,NULL,2288,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small'),
(24,'570672dd-07e8-4840-8150-1a5a9cf47177',3,6,'Vans Men Khaki Shoes','Khaki','Summer','Casual',NULL,NULL,NULL,49495,'https://huggingface.co/datasets/mecha2019/fashion-product-images-small');

INSERT INTO outfit (outfit_id,public_id,user_id,name,occasion) VALUES
(1,'924b4b7c-f0dc-45b5-a45f-2a8d80680aa5',1,'DEMO Outfit 01','Casual'),
(2,'6134a583-5c43-4ab9-98b1-b624658e5a9e',1,'DEMO Outfit 02','Work'),
(3,'21356812-82a1-4f0e-8510-80fae60b9d26',1,'DEMO Outfit 03','Weekend'),
(4,'38e0bc6b-74b9-491b-b40f-241e281b8e50',2,'DEMO Outfit 04','Casual'),
(5,'69b25b55-a755-4676-a99d-bb13cc343d73',2,'DEMO Outfit 05','Work'),
(6,'bab01cca-45b0-4dfd-833f-dc8fb4340b86',2,'DEMO Outfit 06','Weekend'),
(7,'23da0d82-4afb-4749-9540-339d50b92f45',3,'DEMO Outfit 07','Casual'),
(8,'f12220c9-e07c-46cc-9a61-d9ca7c1d0332',3,'DEMO Outfit 08','Work'),
(9,'8fff9217-1501-4ef4-9328-546e286dc211',3,'DEMO Outfit 09','Weekend');

INSERT INTO outfit_item (outfit_id,item_id) VALUES
(1,1),
(1,4),
(2,2),
(2,5),
(3,3),
(3,6),
(4,9),
(4,12),
(5,10),
(5,13),
(6,11),
(6,14),
(7,17),
(7,20),
(8,18),
(8,21),
(9,19),
(9,22);

INSERT INTO wear_history (wear_id,public_id,user_id,outfit_id,worn_date,notes) VALUES
(1,'8a449453-f0a1-4fbb-a83d-800131b8ee07',1,1,'2026-11-10','DEMO FIXTURE — not a real wearing event'),
(2,'11dda147-02ef-447c-a690-dd3b2afa6dc7',1,2,'2026-08-20','DEMO FIXTURE — not a real wearing event'),
(3,'a77006da-94de-4eca-ade0-b9fb641d9a1f',1,3,'2026-11-21','DEMO FIXTURE — not a real wearing event'),
(4,'d38a3179-1bfe-43e8-9c9b-215179e4e754',2,4,'2026-11-10','DEMO FIXTURE — not a real wearing event'),
(5,'c852c2d0-6f17-4e1a-9da4-bff646d00fc0',2,5,'2026-08-20','DEMO FIXTURE — not a real wearing event'),
(6,'b5292c11-26f2-4fab-ae7e-a92ffb31f168',2,6,'2026-11-21','DEMO FIXTURE — not a real wearing event'),
(7,'ef9dff81-e0f5-446b-a671-fbe15fe1d062',3,7,'2026-11-10','DEMO FIXTURE — not a real wearing event'),
(8,'caf56bbf-9aff-4fe0-a990-2d48bd63682a',3,8,'2026-08-20','DEMO FIXTURE — not a real wearing event'),
(9,'155c45d4-b364-46fd-ba91-8e3fd47854c5',3,9,'2026-11-21','DEMO FIXTURE — not a real wearing event'),
(10,'5c4a707b-5f31-48bc-a18b-cb651fb86115',1,1,'2026-10-28','DEMO FIXTURE — not a real wearing event'),
(11,'835b48c9-e3e5-4a26-a2c4-f95f564e0ed1',2,4,'2026-11-11','DEMO FIXTURE — not a real wearing event'),
(12,'76924f97-ab35-43c7-84e9-584de6f7a792',3,7,'2026-10-02','DEMO FIXTURE — not a real wearing event');

-- Never overwrite wear_count with hand-entered numbers.
-- Trigger trg_wear_after_insert computed it from inserted demo wear_history.
SELECT 'category' AS table_name,COUNT(*) AS row_count FROM category
UNION ALL SELECT 'user',COUNT(*) FROM `user`
UNION ALL SELECT 'clothing_item',COUNT(*) FROM clothing_item
UNION ALL SELECT 'outfit',COUNT(*) FROM outfit
UNION ALL SELECT 'outfit_item',COUNT(*) FROM outfit_item
UNION ALL SELECT 'wear_history',COUNT(*) FROM wear_history;
