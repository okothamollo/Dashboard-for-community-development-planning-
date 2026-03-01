import streamlit as st
import pandas as pd
import geopandas as gpd
import osmnx as ox
import plotly.express as px
import plotly.graph_objects as go

st.write("Libraries imported successfully in app.py")

# 1. Load community resource data
place = "Washington, D.C., USA"
tags = {
    'amenity': ['school', 'hospital', 'community_centre']
}
community_df = ox.features.features_from_place(place, tags=tags)
community_Filter_df = community_df[['geometry', 'amenity', 'name']].copy()
community_Filter_df['resource_type'] = community_Filter_df['amenity'].fillna('unknown')
community_Filter_df = community_Filter_df.to_crs(epsg=26918)
st.write("Community resource data loaded and filtered.")
# For debugging locally, you can print:
# st.write(community_Filter_df.head())

# 2. Load unemployment data
unemployment_df = pd.read_excel('Unemployment by ward (by fiscal year, through 2020).xlsx')

# Fill missing 'Data' values by group mean, then overall mean
unemployment_df['Data'] = unemployment_df.groupby(['LocationType', 'Location'])['Data'].transform(lambda x: x.fillna(x.mean()))
unemployment_df['Data'] = unemployment_df['Data'].fillna(unemployment_df['Data'].mean())

# Rename columns for clarity
unemployment_df.rename(columns={'TimeFrame': 'year', 'Data': 'unemployment_rate'}, inplace=True)

# Filter for ward-level unemployment data
wards_unemployment_df = unemployment_df[unemployment_df['LocationType'] == 'Ward'].copy()
st.write("Unemployment data loaded and processed.")
# For debugging locally, you can print:
# st.write(wards_unemployment_df.head())

# 3. Acquire administrative ward boundaries
place_wards = "Washington D.C., USA"
tags_wards = {
    'boundary': 'administrative',
    'admin_level': ['9', '10']
}
wards_df = ox.features_from_place(place_wards, tags=tags_wards)

# Filter to keep only features with 'Ward' in their name or ref
if 'name' in wards_df.columns:
    wards_df = wards_df[wards_df['name'].str.contains('Ward', na=False) | (wards_df.get('ref', pd.Series()).str.contains('Ward', na=False, case=False))]

wards_df = wards_df.to_crs(epsg=26918)
st.write("Ward boundaries loaded and CRS converted.")
# For debugging locally, you can print:
# st.write(wards_df.head())

# 3. Acquire administrative ward boundaries
place_wards = "Washington D.C., USA"
tags_wards = {
    'boundary': 'administrative',
    'admin_level': ['9', '10']
}
wards_df = ox.features_from_place(place_wards, tags=tags_wards)

# Filter to keep only features with 'Ward' in their name or ref
if 'name' in wards_df.columns:
    wards_df = wards_df[wards_df['name'].str.contains('Ward', na=False) | (wards_df.get('ref', pd.Series()).str.contains('Ward', na=False, case=False))]

wards_df = wards_df.to_crs(epsg=26918)
st.write("Ward boundaries loaded and CRS converted.")
# For debugging locally, you can print:
# st.write(wards_df.head())

# 4. Perform spatial joins
community_Filter_wards_df = gpd.sjoin(community_Filter_df, wards_df, how='left', predicate='within')
st.write("Community resources spatially joined with wards.")

# Merge wards_unemployment_df with wards_df for geometry
wards_unemployment_df = wards_unemployment_df.merge(wards_df[['geometry', 'name']],
                                                            left_on='Location',
                                                            right_on='name',
                                                            how='left')
# Convert to GeoDataFrame
wards_unemployment_df = gpd.GeoDataFrame(wards_unemployment_df, geometry='geometry', crs='EPSG:26918')
st.write("Unemployment data merged with ward geometries.")
# For debugging locally, you can print:
# st.write(community_Filter_wards_df.head())
# st.write(wards_unemployment_df.head())

# Calculate resource counts per ward for the bar chart and choropleth map
resource_count_per_ward = community_Filter_wards_df.groupby('name_right').size().reset_index(name='resource_count')

# 5. Generate interactive choropleth map
# Filter wards_unemployment data for latest year (2020)
latest_year = wards_unemployment_df['year'].max()
wards_unemployment_latest = wards_unemployment_df[wards_unemployment_df['year'] == latest_year].copy()

# Merge with resource_count
Choropleth_df = wards_unemployment_latest.merge(resource_count_per_ward, left_on='name', right_on='name_right', how='left')

# Convert Choropleth_df to EPSG:4326 (WGS84) for Mapbox
Choropleth_df_4326 = Choropleth_df.to_crs(epsg=4326)

# Create choropleth map using plotly express
fig = px.choropleth_mapbox(
    Choropleth_df_4326,
    geojson=Choropleth_df_4326.__geo_interface__,
    locations='name',
    featureidkey='properties.name',
    color='unemployment_rate',
    hover_name='Location',
    hover_data={
        "unemployment_rate": ":.2%",
        "resource_count": True,
        "Location": False
    },
    mapbox_style="carto-positron",
    zoom=9.5,
    center={"lat": 38.9072, "lon": -77.0369},
    opacity=0.7,
    title=f"Unemployment Rate and Community Resources in D.C. Wards ({latest_year})",
    color_continuous_scale=px.colors.sequential.Plasma
)

# Overlay point markers representing individual community resources
# Filter community resources without valid geometry or name_right
community_points = community_Filter_wards_df.dropna(subset=['geometry', 'name_right']).copy()

# Convert all geometries to centroids to ensure they are points for plotting
community_points['geometry'] = community_points['geometry'].centroid

# Convert community_points to EPSG:4326 for Plotly Mapbox
community_points_4326 = community_points.to_crs(epsg=4326)

# Extract latitudes and longitudes for scattermapbox
community_points_4326['lon'] = community_points_4326.geometry.x
community_points_4326['lat'] = community_points_4326.geometry.y

fig.add_trace(go.Scattermapbox(
    lat=community_points_4326['lat'],
    lon=community_points_4326['lon'],
    mode='markers',
    marker=dict(
        size=5,
        color='blue',
        opacity=0.8
    ),
    hoverinfo='text',
    hovertext='<b>Resource:</b> ' + community_points_4326['name'].fillna('Unknown') + '<br>' +
              '<b>Type:</b> ' + community_points_4326['resource_type'].fillna('Unknown') + '<br>' +
              '<b>Ward:</b> ' + community_points_4326['name_right'].fillna('Unknown'),
    name='Community Resources'
))

fig.update_layout(
    margin={"r":0,"t":50,"l":0,"b":0},
    autosize=False,
    width=800,
    height=600
)
st.write("Choropleth map generated.")

# 6. Generate a bar chart for resource distribution
resource_type_count_ward = community_Filter_wards_df.groupby(['name_right', 'resource_type']).size().reset_index(name='resource_count')

fig_bar = px.bar(
    resource_type_count_ward,
    x='name_right',
    y='resource_count',
    color='resource_type',
    title='Number of Community Resources per Ward by Type',
    labels={
        'name_right': 'Ward',
        'resource_count': 'Number of Resources',
        'resource_type': 'Resource Type'
    },
    hover_data={'name_right':True,'resource_count':True,'resource_type':True},
    height=500
)
fig_bar.update_layout(xaxis_tickangle=-45)
st.write("Bar chart generated.")

# 7. Streamlit app layout
st.title("Community Development Dashboard for Washington D.C.")

st.header("Unemployment Rates and Community Resource Distribution by Ward")
st.plotly_chart(fig)

st.header("Community Resources by Type per Ward")
st.plotly_chart(fig_bar)

st.write("Streamlit app layout created.")


#  Load community resource data
place = "Washington, D.C., USA"
tags = {
    'amenity': ['school', 'hospital', 'community_centre']
}
community_df = ox.features.features_from_place(place, tags=tags)
community_Filter_df = community_df[['geometry', 'amenity', 'name']].copy()
community_Filter_df['resource_type'] = community_Filter_df['amenity'].fillna('unknown')
community_Filter_df = community_Filter_df.to_crs(epsg=26918)
st.write("Community resource data loaded and filtered.")
# st.write(community_Filter_df.head())

#  Load community resource data
place = "Washington, D.C., USA"
tags = {
    'amenity': ['school', 'hospital', 'community_centre']
}
community_df = ox.features.features_from_place(place, tags=tags)
community_Filter_df = community_df[['geometry', 'amenity', 'name']].copy()
community_Filter_df['resource_type'] = community_Filter_df['amenity'].fillna('unknown')
community_Filter_df = community_Filter_df.to_crs(epsg=26918)
st.write("Community resource data loaded and filtered.")
# st.write(community_Filter_df.head())

# Load unemployment data
unemployment_df = pd.read_excel('Unemployment by ward (by fiscal year, through 2020).xlsx')

# Fill missing 'Data' values by group mean, then overall mean
unemployment_df['Data'] = unemployment_df.groupby(['LocationType', 'Location'])['Data'].transform(lambda x: x.fillna(x.mean()))
unemployment_df['Data'] = unemployment_df['Data'].fillna(unemployment_df['Data'].mean())

# Rename columns for clarity
unemployment_df.rename(columns={'TimeFrame': 'year', 'Data': 'unemployment_rate'}, inplace=True)

# Filter for ward-level unemployment data
wards_unemployment_df = unemployment_df[unemployment_df['LocationType'] == 'Ward'].copy()
st.write("Unemployment data loaded and processed.")
# For debugging locally, you can print:
# st.write(wards_unemployment_df.head())

#  Load community resource data
place = "Washington, D.C., USA"
tags = {
    'amenity': ['school', 'hospital', 'community_centre']
}
community_df = ox.features.features_from_place(place, tags=tags)
community_Filter_df = community_df[['geometry', 'amenity', 'name']].copy()
community_Filter_df['resource_type'] = community_Filter_df['amenity'].fillna('unknown')
community_Filter_df = community_Filter_df.to_crs(epsg=26918)
st.write("Community resource data loaded and filtered.")

# Load unemployment data
unemployment_df = pd.read_excel('Unemployment by ward (by fiscal year, through 2020).xlsx')

# Fill missing 'Data' values by group mean, then overall mean
unemployment_df['Data'] = unemployment_df.groupby(['LocationType', 'Location'])['Data'].transform(lambda x: x.fillna(x.mean()))
unemployment_df['Data'] = unemployment_df['Data'].fillna(unemployment_df['Data'].mean())

# Rename columns for clarity
unemployment_df.rename(columns={'TimeFrame': 'year', 'Data': 'unemployment_rate'}, inplace=True)

# Filter for ward-level unemployment data
wards_unemployment_df = unemployment_df[unemployment_df['LocationType'] == 'Ward'].copy()
st.write("Unemployment data loaded and processed.")

# Fetch administrative ward boundaries
place_wards = "Washington D.C., USA"
tags_wards = {
    'boundary': 'administrative',
    'admin_level': ['9', '10']
}
wards_df = ox.features_from_place(place_wards, tags=tags_wards)

# Filter to keep only features with 'Ward' in their name or ref
if 'name' in wards_df.columns:
    wards_df = wards_df[wards_df['name'].str.contains('Ward', na=False) | (wards_df.get('ref', pd.Series()).str.contains('Ward', na=False, case=False))]

wards_df = wards_df.to_crs(epsg=26918)
st.write("Ward boundaries loaded and CRS converted.")

#  Perform spatial joins
community_Filter_wards_df = gpd.sjoin(community_Filter_df, wards_df, how='left', predicate='within')
st.write("Community resources spatially joined with wards.")

# Merge wards_unemployment_df with wards_df for geometry
wards_unemployment_df = wards_unemployment_df.merge(wards_df[['geometry', 'name']],
                                                            left_on='Location',
                                                            right_on='name',
                                                            how='left')
# Convert to GeoDataFrame
wards_unemployment_df = gpd.GeoDataFrame(wards_unemployment_df, geometry='geometry', crs='EPSG:26918')
st.write("Unemployment data merged with ward geometries.")

# Calculate resource counts per ward for the bar chart and choropleth map
resource_count_per_ward = community_Filter_wards_df.groupby('name_right').size().reset_index(name='resource_count')

# Generate interactive choropleth map
# Filter wards_unemployment data for latest year (2020)
latest_year = wards_unemployment_df['year'].max()
wards_unemployment_latest = wards_unemployment_df[wards_unemployment_df['year'] == latest_year].copy()

# Merge with resource_count
Choropleth_df = wards_unemployment_latest.merge(resource_count_per_ward, left_on='name', right_on='name_right', how='left')

# Convert Choropleth_df to EPSG:4326 (WGS84) for Mapbox
Choropleth_df_4326 = Choropleth_df.to_crs(epsg=4326)

# Create choropleth map using plotly express
fig = px.choropleth_mapbox(
    Choropleth_df_4326,
    geojson=Choropleth_df_4326.__geo_interface__,
    locations='name',
    featureidkey='properties.name',
    color='unemployment_rate',
    hover_name='Location',
    hover_data={
        "unemployment_rate": ":.2%",
        "resource_count": True,
        "Location": False
    },
    mapbox_style="carto-positron",
    zoom=9.5,
    center={"lat": 38.9072, "lon": -77.0369},
    opacity=0.7,
    title=f"Unemployment Rate and Community Resources in D.C. Wards ({latest_year})",
    color_continuous_scale=px.colors.sequential.Plasma
)

# Overlay point markers representing individual community resources
# Filter community resources without valid geometry or name_right
community_points = community_Filter_wards_df.dropna(subset=['geometry', 'name_right']).copy()

# Convert all geometries to centroids to ensure they are points for plotting
community_points['geometry'] = community_points['geometry'].centroid

# Convert community_points to EPSG:4326 for Plotly Mapbox
community_points_4326 = community_points.to_crs(epsg=4326)

# Extract latitudes and longitudes for scattermapbox
community_points_4326['lon'] = community_points_4326.geometry.x
community_points_4326['lat'] = community_points_4326.geometry.y

fig.add_trace(go.Scattermapbox(
    lat=community_points_4326['lat'],
    lon=community_points_4326['lon'],
    mode='markers',
    marker=dict(
        size=5,
        color='blue',
        opacity=0.8
    ),
    hoverinfo='text',
    hovertext='<b>Resource:</b> ' + community_points_4326['name'].fillna('Unknown') + '<br>' +
              '<b>Type:</b> ' + community_points_4326['resource_type'].fillna('Unknown') + '<br>' +
              '<b>Ward:</b> ' + community_points_4326['name_right'].fillna('Unknown'),
    name='Community Resources'
))

fig.update_layout(
    margin={"r":0,"t":50,"l":0,"b":0},
    autosize=False,
    width=800,
    height=600
)
st.write("Choropleth map generated.")

# Generate a bar chart for resource distribution
resource_type_count_ward = community_Filter_wards_df.groupby(['name_right', 'resource_type']).size().reset_index(name='resource_count')

fig_bar = px.bar(
    resource_type_count_ward,
    x='name_right',
    y='resource_count',
    color='resource_type',
    title='Number of Community Resources per Ward by Type',
    labels={
        'name_right': 'Ward',
        'resource_count': 'Number of Resources',
        'resource_type': 'Resource Type'
    },
    hover_data={'name_right':True,'resource_count':True,'resource_type':True},
    height=500
)
fig_bar.update_layout(xaxis_tickangle=-45)
st.write("Bar chart generated.")

#  Streamlit app layout
st.title("Community Development Dashboard for Washington D.C.")

st.header("Unemployment Rates and Community Resource Distribution by Ward")
st.plotly_chart(fig)

st.header("Community Resources by Type per Ward")
st.plotly_chart(fig_bar)

st.write("Streamlit app layout created.")

