awk -F'"' '/^version =/ { split($2, a, "."); printf "version = \"%s.%s.%s\"\n", a[1], a[2], a[3]+1; next } { print }' ./blender_manifest.toml > ./temp.toml 
rm ./blender_manifest.toml
cp temp.toml ./blender_manifest.toml

# zip -r shape_keys_tools.zip ./shape_keys_tools

rsync -rv --exclude='.git*' "/home/peterkaptein/Documents/3D/Blender scripts/shape_keys_plus-pk/shape_keys_tools" "/home/peterkaptein/.config/blender/4.5/extensions/user_default/"