import streamlit as st
import pandas as pd
from streamlit_gsheets import GSheetsConnection

# Configuración de página
st.set_page_config(page_title="Control de Pedidos - Sopazo Tía Migdalia", layout="wide", page_icon="🍲")

st.title("🍲 Control de Pedidos - Sopazo Tía Migdalia")

# --- CONEXIÓN A DATOS ---
conn = st.connection("gsheets", type=GSheetsConnection)

# Cargar datos de la hoja en tiempo real
df = conn.read(ttl="0s")

# Normalizar columnas necesarias
expected_cols = ["Cliente", "Cel", "Vendedor", "Cantidad", "Tipo", "Monto Bs", "Monto Divisas", "Método de Pago", "N° Referencia", "Dirección"]
for col in expected_cols:
    if col not in df.columns:
        df[col] = ""

# --- BARRA LATERAL: CONFIGURACIÓN Y PARÁMETROS ---
st.sidebar.header("⚙️ Configuración General")
valor_sopa = st.sidebar.number_input("Valor por Sopa ($)", value=5.00, step=0.50, min_value=0.1)
tasa_bcv = st.sidebar.number_input("Tasa BCV (Bs/$)", value=756.71, step=0.01, min_value=0.01)

st.sidebar.divider()
st.sidebar.info("💡 La tasa BCV recalcula automáticamente todos los equivalentes en Bolívares en pantalla y en las estadísticas.")

# --- PESTAÑAS PRINCIPALES ---
tab_registro, tab_editar, tab_tabla, tab_stats = st.tabs([
    "➕ Registrar Pedido", 
    "✏️ Modificar / Actualizar Pedido", 
    "📋 Lista de Pedidos", 
    "📈 Estadísticas y Totales"
])

# ---------------------------------------------------------
# PESTAÑA 1: FORMULARIO DE CARGA
# ---------------------------------------------------------
with tab_registro:
    st.subheader("Cargar Nuevo Pedido")
    with st.form("form_nuevo_pedido", clear_on_submit=True):
        col1, col2, col3 = st.columns(3)
        
        with col1:
            cliente = st.text_input("Cliente *")
            celular = st.text_input("Teléfono / Celular")
            vendedor = st.text_input("Vendedor (Voluntario) *")
            
        with col2:
            cantidad = st.number_input("Cantidad de Sopas *", min_value=1, step=1, value=2)
            tipo = st.selectbox("Tipo de Entrega *", ["Sitio", "Delivery"])
            metodo_pago = st.selectbox("Método de Pago", ["Pendiente por Pago", "Pago Móvil", "Efectivo $", "Efectivo Bs", "Zelle", "Otro"])
            
        with col3:
            monto_usd = cantidad * valor_sopa
            monto_bs = monto_usd * tasa_bcv
            
            st.metric("Monto en Divisas", f"${monto_usd:,.2f}")
            st.metric("Monto en Bolívares", f"Bs. {monto_bs:,.2f}")
            num_ref = st.text_input("N° de Referencia (Si aplica)")

        direccion = st.text_area("Dirección (Requerido para Delivery)", height=70)
        
        btn_guardar = st.form_submit_button("💾 Guardar Pedido", use_container_width=True)

    if btn_guardar:
        if not cliente.strip() or not vendedor.strip():
            st.error("⚠️ Los campos 'Cliente' y 'Vendedor' son obligatorios.")
        elif tipo == "Delivery" and not direccion.strip():
            st.error("⚠️ Ingrese la dirección para pedidos en modo 'Delivery'.")
        else:
            nuevo_row = pd.DataFrame([{
                "Cliente": cliente.strip(),
                "Cel": celular.strip(),
                "Vendedor": vendedor.strip(),
                "Cantidad": int(cantidad),
                "Tipo": tipo,
                "Monto Bs": round(monto_bs, 2),
                "Monto Divisas": round(monto_usd, 2),
                "Método de Pago": metodo_pago,
                "N° Referencia": num_ref.strip(),
                "Dirección": direccion.strip() if tipo == "Delivery" else ""
            }])
            
            # Limpiar filas vacías y guardar
            df_clean = df.dropna(subset=["Cliente"]).copy() if not df.empty else pd.DataFrame()
            df_updated = pd.concat([df_clean, nuevo_row], ignore_index=True)
            conn.update(data=df_updated)
            st.success(f"✅ Pedido de '{cliente}' registrado con éxito.")
            st.rerun()

# ---------------------------------------------------------
# PESTAÑA 2: MODIFICAR / ACTUALIZAR PEDIDO EXISTENTE
# ---------------------------------------------------------
with tab_editar:
    st.subheader("✏️ Modificar o Completar Pago de un Pedido")
    
    df_valid = df.dropna(subset=["Cliente"]).copy() if not df.empty else pd.DataFrame()
    
    if not df_valid.empty:
        # Crear opciones de selección combinando índice y nombre del cliente
        opciones_pedidos = [f"{idx} | {row['Cliente']} ({row['Vendedor']}) - Sopas: {row['Cantidad']}" for idx, row in df_valid.iterrows()]
        
        pedido_seleccionado = st.selectbox("Seleccione el pedido a modificar:", opciones_pedidos)
        
        if pedido_seleccionado:
            # Obtener el índice original en la tabla
            row_idx = int(pedido_seleccionado.split(" | ")[0])
            row_data = df_valid.loc[row_idx]
            
            st.info(f"Editando el pedido de **{row_data['Cliente']}**")
            
            with st.form("form_editar_pedido"):
                ecol1, ecol2, ecol3 = st.columns(3)
                
                with ecol1:
                    e_cliente = st.text_input("Cliente *", value=str(row_data["Cliente"]))
                    e_celular = st.text_input("Teléfono / Celular", value=str(row_data["Cel"] if pd.notna(row_data["Cel"]) else ""))
                    e_vendedor = st.text_input("Vendedor *", value=str(row_data["Vendedor"]))
                    
                with ecol2:
                    cant_val = int(row_data["Cantidad"]) if pd.notna(row_data["Cantidad"]) else 1
                    e_cantidad = st.number_input("Cantidad de Sopas *", min_value=1, step=1, value=cant_val)
                    
                    tipo_lista = ["Sitio", "Delivery"]
                    tipo_idx = tipo_lista.index(row_data["Tipo"]) if row_data["Tipo"] in tipo_lista else 0
                    e_tipo = st.selectbox("Tipo de Entrega *", tipo_lista, index=tipo_idx)
                    
                    pago_lista = ["Pendiente por Pago", "Pago Móvil", "Efectivo $", "Efectivo Bs", "Zelle", "Otro"]
                    pago_idx = pago_lista.index(row_data["Método de Pago"]) if row_data["Método de Pago"] in pago_lista else 0
                    e_metodo_pago = st.selectbox("Método de Pago", pago_lista, index=pago_idx)
                    
                with ecol3:
                    e_monto_usd = e_cantidad * valor_sopa
                    e_monto_bs = e_monto_usd * tasa_bcv
                    
                    st.metric("Monto Recalculado ($)", f"${e_monto_usd:,.2f}")
                    st.metric("Monto Recalculado (Bs)", f"Bs. {e_monto_bs:,.2f}")
                    
                    ref_val = str(row_data["N° Referencia"]) if pd.notna(row_data["N° Referencia"]) else ""
                    e_num_ref = st.text_input("N° de Referencia", value=ref_val)

                dir_val = str(row_data["Dirección"]) if pd.notna(row_data["Dirección"]) else ""
                e_direccion = st.text_area("Dirección", value=dir_val, height=70)
                
                btn_actualizar = st.form_submit_button("🔄 Actualizar Pedido", use_container_width=True)
                
            if btn_actualizar:
                # Actualizar los valores en la fila seleccionada
                df_valid.at[row_idx, "Cliente"] = e_cliente.strip()
                df_valid.at[row_idx, "Cel"] = e_celular.strip()
                df_valid.at[row_idx, "Vendedor"] = e_vendedor.strip()
                df_valid.at[row_idx, "Cantidad"] = int(e_cantidad)
                df_valid.at[row_idx, "Tipo"] = e_tipo
                df_valid.at[row_idx, "Monto Bs"] = round(e_monto_bs, 2)
                df_valid.at[row_idx, "Monto Divisas"] = round(e_monto_usd, 2)
                df_valid.at[row_idx, "Método de Pago"] = e_metodo_pago
                df_valid.at[row_idx, "N° Referencia"] = e_num_ref.strip()
                df_valid.at[row_idx, "Dirección"] = e_direccion.strip() if e_tipo == "Delivery" else ""
                
                # Guardar en Google Sheets
                conn.update(data=df_valid)
                st.success("✅ Pedido actualizado correctamente en la base de datos.")
                st.rerun()
    else:
        st.info("No hay pedidos para editar todavía.")

# ---------------------------------------------------------
# PESTAÑA 3: TABLA DE DATOS DETALLADA
# ---------------------------------------------------------
with tab_tabla:
    st.subheader("Base de Datos de Pedidos")
    
    df_valid = df.dropna(subset=["Cliente"]).copy() if not df.empty else pd.DataFrame()
    
    if not df_valid.empty:
        df_valid["Cantidad"] = pd.to_numeric(df_valid["Cantidad"], errors="coerce").fillna(0)
        df_valid["Monto Divisas"] = df_valid["Cantidad"] * valor_sopa
        df_valid["Monto Bs"] = df_valid["Monto Divisas"] * tasa_bcv
        
        st.dataframe(
            df_valid.style.format({
                "Cantidad": "{:.0f}",
                "Monto Divisas": "${:,.2f}",
                "Monto Bs": "Bs. {:,.2f}"
            }),
            use_container_width=True
        )
    else:
        st.info("No hay pedidos registrados aún.")

# ---------------------------------------------------------
# PESTAÑA 4: ESTADÍSTICAS Y TOTALES
# ---------------------------------------------------------
with tab_stats:
    st.subheader("📊 Resumen Ejecutivo y Estadísticas")
    
    df_stats = df.dropna(subset=["Cliente"]).copy() if not df.empty else pd.DataFrame()
    
    if not df_stats.empty:
        df_stats["Cantidad"] = pd.to_numeric(df_stats["Cantidad"], errors="coerce").fillna(0)
        df_stats["USD"] = df_stats["Cantidad"] * valor_sopa
        df_stats["BS"] = df_stats["USD"] * tasa_bcv
        
        # 1. TARJETAS MÉTRICAS PRINCIPALES
        m1, m2, m3, m4 = st.columns(4)
        total_sopas = df_stats["Cantidad"].sum()
        total_usd = df_stats["USD"].sum()
        total_bs = df_stats["BS"].sum()
        total_pedidos = len(df_stats)
        
        m1.metric("Total Sopas Vendidas", f"{total_sopas:.0f}")
        m2.metric("Total Recaudado ($)", f"${total_usd:,.2f}")
        m3.metric("Total Recaudado (Bs)", f"Bs. {total_bs:,.2f}")
        m4.metric("Total Pedidos", f"{total_pedidos}")
        
        st.divider()
        
        # 2. DESGLOSE POR TIPO DE ENTREGA Y MÉTODOS DE PAGO
        c_del1, c_del2 = st.columns(2)
        
        with c_del1:
            st.markdown("### 🛵 Desglose por Tipo de Entrega")
            by_tipo = df_stats.groupby("Tipo").agg(
                Sopas=("Cantidad", "sum"),
                Total_USD=("USD", "sum"),
                Total_BS=("BS", "sum")
            ).reset_index()
            st.dataframe(
                by_tipo.style.format({"Sopas": "{:.0f}", "Total_USD": "${:,.2f}", "Total_BS": "Bs. {:,.2f}"}),
                use_container_width=True
            )
            
        with c_del2:
            st.markdown("### 💳 Estado y Método de Pago")
            by_pago = df_stats.groupby("Método de Pago").agg(
                Pedidos=("Cantidad", "count"),
                Sopas=("Cantidad", "sum"),
                Total_USD=("USD", "sum")
            ).reset_index()
            st.dataframe(
                by_pago.style.format({"Pedidos": "{:.0f}", "Sopas": "{:.0f}", "Total_USD": "${:,.2f}"}),
                use_container_width=True
            )
            
        st.divider()
        
        # 3. TOTALES POR VENDEDOR Y POR CLIENTE
        col_vend, col_cli = st.columns(2)
        
        with col_vend:
            st.markdown("### 👨‍🍳 Totales por Vendedor")
            by_vendedor = df_stats.groupby("Vendedor").agg(
                Sopas=("Cantidad", "sum"),
                Total_USD=("USD", "sum")
            ).sort_values(by="Sopas", ascending=False).reset_index()
            
            st.dataframe(
                by_vendedor.style.format({"Sopas": "{:.0f}", "Total_USD": "${:,.2f}"}),
                use_container_width=True
            )
            
        with col_cli:
            st.markdown("### 👤 Top Clientes")
            by_cliente = df_stats.groupby("Cliente").agg(
                Sopas=("Cantidad", "sum"),
                Total_USD=("USD", "sum")
            ).sort_values(by="Sopas", ascending=False).reset_index()
            
            st.dataframe(
                by_cliente.style.format({"Sopas": "{:.0f}", "Total_USD": "${:,.2f}"}),
                use_container_width=True
            )
    else:
        st.info("Registre pedidos para visualizar las estadísticas completas.")
